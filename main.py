"""Entrypoint for platforms that load a file, such as FastMCP Cloud (`main.py:mcp`).

The package lives in `src/` and those platforms may install only the dependencies and
not the project, so `src/` is put on the path before importing the server. Locally, in
Docker and in Claude Desktop, use the `odoo-mcp` command instead.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from odoo_mcp.server import mcp  # noqa: E402

__all__ = ["mcp"]
