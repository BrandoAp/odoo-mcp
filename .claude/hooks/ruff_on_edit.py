"""PostToolUse: format and lint with ruff the .py file Claude just edited.

If ruff finds errors it cannot fix by itself, it exits with code 2 so Claude sees the
output and fixes them.

Runs on macOS, Linux and Windows: paths are compared after normalizing case and
separators, because on Windows the same folder can arrive as `C:\\...` or `c:/...`.
"""

import json
import os
import subprocess
import sys


def _normalize(path: str) -> str:
    return os.path.normcase(os.path.realpath(path))


def _inside(path: str, folder: str) -> bool:
    try:
        return os.path.commonpath([_normalize(path), _normalize(folder)]) == _normalize(folder)
    except ValueError:  # different drives on Windows
        return False


data = json.load(sys.stdin)
path = data.get("tool_input", {}).get("file_path", "")
project = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()

if not path.endswith(".py") or not _inside(path, project):
    sys.exit(0)

subprocess.run(["uv", "run", "--quiet", "ruff", "format", path], cwd=project, capture_output=True)
check = subprocess.run(
    ["uv", "run", "--quiet", "ruff", "check", "--fix", path],
    cwd=project,
    capture_output=True,
    text=True,
)
if check.returncode != 0:
    print(check.stdout + check.stderr, file=sys.stderr)
    sys.exit(2)
