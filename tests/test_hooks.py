"""Claude Code hooks in .claude/: they must work on macOS, Linux and Windows."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / ".claude" / "hooks"
# Python on Windows needs SYSTEMROOT to start; PATH stays empty so `uv` is unreachable.
SYSTEM_ENV = {k: v for k, v in os.environ.items() if k.upper() == "SYSTEMROOT"}


def run_hook(script: str, file_path: str, project: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOKS / script)],
        input=json.dumps({"tool_input": {"file_path": file_path}}),
        capture_output=True,
        text=True,
        env={"CLAUDE_PROJECT_DIR": str(project), "PATH": "", **SYSTEM_ENV},
    )


def test_hooks_run_through_uv_not_python3() -> None:
    # `python3` is a Microsoft Store stub on Windows: it exits with 49, which Claude
    # Code treats as a non-blocking error, so protect_files.py would never block.
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    commands = [
        hook["command"]
        for entries in settings["hooks"].values()
        for entry in entries
        for hook in entry["hooks"]
    ]
    assert commands
    assert all(command.startswith("uv run --no-project ") for command in commands)
    assert not any("python3" in command for command in commands)


@pytest.mark.parametrize("name", [".env", "uv.lock"])
def test_protect_files_blocks_secrets_and_lockfile(name: str) -> None:
    result = run_hook("protect_files.py", f"{ROOT.as_posix()}/{name}")
    assert result.returncode == 2
    assert "Blocked" in result.stderr


def test_protect_files_allows_other_files() -> None:
    assert run_hook("protect_files.py", f"{ROOT.as_posix()}/README.md").returncode == 0


@pytest.mark.parametrize("name", ["README.md", "notes.txt"])
def test_ruff_hook_skips_non_python_files(name: str) -> None:
    # PATH is empty, so reaching `uv` would fail: exit 0 proves it was skipped.
    assert run_hook("ruff_on_edit.py", str(ROOT / name)).returncode == 0


def test_ruff_hook_skips_files_outside_the_project(tmp_path: Path) -> None:
    project = tmp_path / "project"
    sibling = tmp_path / "project-other" / "module.py"  # shares the prefix
    project.mkdir()
    assert run_hook("ruff_on_edit.py", str(sibling), project).returncode == 0


@pytest.mark.skipif(sys.platform != "win32", reason="Windows paths are case-insensitive")
def test_ruff_hook_matches_project_regardless_of_case(tmp_path: Path) -> None:
    # A path inside the project with a different case must not be skipped: with an
    # empty PATH the call to `uv` fails, so the hook does not exit with 0.
    project = tmp_path / "Project"
    project.mkdir()
    result = run_hook("ruff_on_edit.py", str(project / "module.py").lower(), project)
    assert result.returncode != 0
