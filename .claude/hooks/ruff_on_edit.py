"""PostToolUse: format and lint with ruff the .py file Claude just edited.

If ruff finds errors it cannot fix by itself, it exits with code 2 so Claude sees the
output and fixes them.
"""

import json
import os
import subprocess
import sys

data = json.load(sys.stdin)
path = data.get("tool_input", {}).get("file_path", "")
project = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())

if not path.endswith(".py") or not os.path.abspath(path).startswith(project):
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
