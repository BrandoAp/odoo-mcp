import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import connection


async def test_check_connection(client: OdooClient) -> None:
    status = await connection.check_connection(client)
    assert status.model_dump() == {
        "server_version": "18.0+e",
        "database": "test_db",
        "uid": 7,
        "user_name": "Monitor Bot",
        "login": "bot@example.com",
        "company": "Acme",
    }


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(connection, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("check_connection")
    assert result.structured_content is not None
    assert result.structured_content["user_name"] == "Monitor Bot"
