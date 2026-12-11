import importlib.util
from pathlib import Path

from odoo_mcp.server import mcp

ROOT = Path(__file__).resolve().parents[1]


def test_root_entrypoint_exposes_the_server() -> None:
    spec = importlib.util.spec_from_file_location("root_main", ROOT / "main.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.mcp is mcp
