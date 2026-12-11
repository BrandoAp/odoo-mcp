"""PreToolUse: stop Claude from editing `.env` (real Odoo credentials) or `uv.lock`.

`uv.lock` only changes through `uv add`, `uv add --dev` or `uv remove` (see CLAUDE.md).
Exits with code 2 to block the edit and tell Claude why.
"""

import json
import os
import sys

data = json.load(sys.stdin)
name = os.path.basename(data.get("tool_input", {}).get("file_path", ""))

if name == ".env":
    print(
        "Blocked: .env holds the real Odoo credentials. Ask the user to edit it.",
        file=sys.stderr,
    )
    sys.exit(2)
if name == "uv.lock":
    print(
        "Blocked: uv.lock is never edited by hand. Use `uv add`, `uv add --dev` or `uv remove`.",
        file=sys.stderr,
    )
    sys.exit(2)
