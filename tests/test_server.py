from odoo_mcp.server import mcp


def test_server_name() -> None:
    assert mcp.name == "odoo-mcp"
