# Template: tests/test_data_<name>_tool.py
from datetime import UTC, datetime
from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import data_example
from tests.conftest import by_model

NOW = datetime(2026, 11, 18, 14, 0, 0, tzinfo=UTC)


@pytest.fixture
def example_data(odoo_results: dict[tuple[str, str], Any]) -> None:
    # One answer per (model, method), with the REAL format of each field
    # (date "YYYY-MM-DD", datetime "YYYY-MM-DD HH:MM:SS", many2one [id, name], False).
    # A value can be a callable(args, kwargs) to answer per domain.
    odoo_results[("object", "execute_kw")] = by_model(
        {
            ("some.model", "search_read"): [
                {"id": 1, "name": "Healthy", "due_date": "2027-01-01",
                 "create_date": "2026-11-01 10:00:00"},
                {"id": 2, "name": "Late", "due_date": "2026-09-01",
                 "create_date": "2026-08-01 10:00:00"},
                {"id": 3, "name": False, "due_date": False, "create_date": False},
            ],
        }
    )  # fmt: skip


async def test_flags_findings(client: OdooClient, example_data: None) -> None:
    report = await data_example.data_example(client, now=NOW)
    assert report.scanned == 3
    assert [(f.record_id, f.rule, f.severity) for f in report.findings] == [
        (2, "rule_a", "warning")
    ]


async def test_min_severity_and_limit(client: OdooClient, example_data: None) -> None:
    report = await data_example.data_example(client, min_severity="critical", now=NOW)
    assert (report.findings, report.truncated) == ([], False)


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, example_data: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data_example, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("data_example")
    assert result.structured_content is not None
    assert result.structured_content["check"] == "data_example"
