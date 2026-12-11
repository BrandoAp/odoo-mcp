# Template: tests/test_<name>_tool.py
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import example

NOW = datetime(2026, 11, 18, 14, 0, 0, tzinfo=UTC)

# One list of rows per model, with the REAL format of each field
# (date "YYYY-MM-DD", datetime "YYYY-MM-DD HH:MM:SS", many2one [id, name], False).
ODOO: dict[str, Any] = {
    "some.model": [
        {"id": 1, "name": "Healthy", "due_date": "2027-01-01"},
        {"id": 2, "name": "Overdue", "due_date": "2026-11-01"},
        {"id": 3, "name": "No date", "due_date": False},
    ],
}


@pytest.fixture
def example_data(odoo_results: dict[tuple[str, str], Any]) -> None:
    # params["args"] = [db, uid, key, model, method, args, kwargs]
    def respond(params: dict[str, Any]) -> httpx.Response:
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": ODOO[params["args"][3]]})

    odoo_results[("object", "execute_kw")] = respond


async def test_flags_problems(client: OdooClient, example_data: None) -> None:
    report = await example.example_tool(client, now=NOW)
    assert [(i.id, i.problems) for i in report.issues] == [(2, ["problem_a"])]


async def test_limit(client: OdooClient, example_data: None) -> None:
    report = await example.example_tool(client, limit=0, now=NOW)
    assert (report.issues_count, report.issues) == (1, [])


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, example_data: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(example, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("example_tool")
    assert result.structured_content is not None
    assert result.structured_content["issues_count"] == 1
