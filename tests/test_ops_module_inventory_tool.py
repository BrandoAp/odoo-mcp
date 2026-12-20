from datetime import UTC, datetime
from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import ops_module_inventory
from tests.conftest import by_model

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def module(name: str, author: str | bool, version: str | bool = "18.0.1.0.0") -> dict[str, Any]:
    return {
        "id": hash(name) % 1000,
        "name": name,
        "shortdesc": name.title(),
        "author": author,
        "latest_version": version,
        "license": "LGPL-3",
    }


@pytest.fixture
def modules(odoo_results: dict[tuple[str, str], Any]) -> None:
    odoo_results[("object", "execute_kw")] = by_model(
        {
            ("ir.module.module", "search_read"): [
                module("base", "Odoo S.A."),
                module("sale", "Odoo S.A.", False),  # official: never flagged
                module("partner_firstname", "Camptocamp, Odoo Community Association (OCA)"),
                module("acme_custom", False),
                module("acme_report", "Acme Corp", False),
            ]
        }
    )


async def test_counts_by_origin_and_lists_other_modules(client: OdooClient, modules: None) -> None:
    report = await ops_module_inventory.ops_module_inventory(client, now=NOW)
    assert report.installed == 5
    assert report.by_origin == {"odoo": 2, "oca": 1, "other": 2}
    assert [m.name for m in report.modules] == ["acme_custom", "acme_report"]
    assert report.truncated is False


async def test_flags_third_party_modules_without_author_or_version(
    client: OdooClient, modules: None
) -> None:
    report = await ops_module_inventory.ops_module_inventory(client, origin="oca", now=NOW)
    assert [m.name for m in report.modules] == ["partner_firstname"]
    assert [(f.module, f.rule) for f in report.findings] == [
        ("acme_custom", "missing_author"),
        ("acme_report", "missing_version"),
    ]


async def test_limit_truncates_the_list(client: OdooClient, modules: None) -> None:
    report = await ops_module_inventory.ops_module_inventory(client, origin="any", limit=2, now=NOW)
    assert (len(report.modules), report.truncated) == (2, True)


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, modules: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ops_module_inventory, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("ops_module_inventory", {"origin": "any"})
    assert result.structured_content is not None
    assert result.structured_content["installed"] == 5
