from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import module_updates as tool

NOW = datetime(2026, 12, 9, 15, 0, 0, tzinfo=UTC)


def module(name: str, state: str, code: str | bool, db: str | bool) -> dict[str, Any]:
    return {
        "id": len(name),
        "name": name,
        "shortdesc": name.title(),
        "author": "Acme",
        "state": state,
        "installed_version": code,
        "latest_version": db,
        "write_date": "2026-12-09 13:57:52",
        "write_uid": [1, "OdooBot"],
    }


ROWS = [
    module("acme_base", "installed", "18.0.1.1.0", "18.0.1.1.0"),
    module("acme_hr", "installed", "18.0.1.1.0", "18.0.1.0.0"),
    module("studio_customization", "installed", "18.0.1.0", False),
    module("old_module", "installed", False, "18.0.1.0"),
    module("acme_sale", "to upgrade", "18.0.2.0.0", "18.0.2.0.0"),
]


@pytest.fixture
def odoo(odoo_results: dict[tuple[str, str], Any]) -> list[Any]:
    calls: list[Any] = []

    def respond(params: dict[str, Any]) -> httpx.Response:
        calls.append(params["args"][5])
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": ROWS})

    odoo_results[("object", "execute_kw")] = respond
    return calls


async def test_compares_code_and_database_versions(client: OdooClient, odoo: list[Any]) -> None:
    report = await tool.module_update_status(client, now=NOW)

    assert report.reviewed == 5
    assert report.by_state == {"installed": 4, "to upgrade": 1}
    assert report.problem_counts == {
        "pending_operation": 1,
        "code_missing": 1,
        "pending_upgrade": 1,
        "no_db_version": 1,
    }
    assert [(m.name, m.problem) for m in report.modules] == [
        ("acme_sale", "pending_operation"),
        ("old_module", "code_missing"),
        ("acme_hr", "pending_upgrade"),
        ("studio_customization", "no_db_version"),
        ("acme_base", None),
    ]
    upgrade = report.modules[2]
    assert (upgrade.db_version, upgrade.code_version, upgrade.up_to_date) == (
        "18.0.1.0.0",
        "18.0.1.1.0",
        False,
    )
    assert report.modules[-1].up_to_date


async def test_filters_custom_modules_by_default(client: OdooClient, odoo: list[Any]) -> None:
    await tool.module_update_status(client, now=NOW)
    await tool.module_update_status(client, include_odoo=True, name="acme", limit=1, now=NOW)

    custom, everything = odoo[0][0], odoo[1][0]
    assert ["author", "!=", "Odoo S.A."] in custom
    assert ["author", "!=", "Odoo S.A."] not in everything
    assert ["name", "ilike", "acme"] in everything


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, odoo: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tool, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("module_update_status")
    assert result.structured_content is not None
    assert result.structured_content["issues_count"] == 4
