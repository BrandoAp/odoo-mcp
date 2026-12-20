from datetime import UTC, datetime
from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import data_crm_lead_integrity
from tests.conftest import by_model

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def lead(id: int, **values: Any) -> dict[str, Any]:
    return {
        "id": id,
        "name": f"Deal {id}",
        "user_id": [2, "Jane Smith"],
        "partner_id": [3, "Acme Corp"],
        "activity_ids": [40 + id],
        "date_deadline": "2026-12-31",  # date field
        "expected_revenue": 1200.0,
        "create_date": "2026-11-01 10:00:00",  # datetime field
        **values,
    }


def leads(args: list[Any], _kwargs: dict[str, Any]) -> list[dict[str, Any]]:
    if data_crm_lead_integrity.WON in args[0]:
        return [
            {"id": 8, "name": "Won with order", "order_ids": [5], "date_closed": False},
            {
                "id": 9,
                "name": "Won, no order",
                "order_ids": [],
                "date_closed": "2026-11-21 08:00:00",
            },
        ]
    return [
        lead(1),  # complete
        lead(2, user_id=False, partner_id=False),
        lead(3, activity_ids=[], expected_revenue=0.0),
        lead(4, date_deadline="2026-11-11"),
    ]


@pytest.fixture
def crm(odoo_results: dict[tuple[str, str], Any]) -> dict[tuple[str, str], Any]:
    table: dict[tuple[str, str], Any] = {
        ("crm.lead", "search_read"): leads,
        ("crm.lead", "fields_get"): {"order_ids": {"type": "one2many"}},
    }
    odoo_results[("object", "execute_kw")] = by_model(table)
    return table


async def test_flags_incomplete_and_inconsistent_opportunities(
    client: OdooClient, crm: dict[tuple[str, str], Any]
) -> None:
    report = await data_crm_lead_integrity.data_crm_lead_integrity(client, now=NOW)
    assert report.scanned == 6
    assert [(f.record_id, f.rule, f.severity, f.age_days) for f in report.findings] == [
        (2, "no_customer", "warning", 29),
        (2, "no_salesperson", "warning", 29),
        (4, "past_expected_close", "warning", 20),
        (9, "won_without_order", "warning", 10),
        (3, "no_next_activity", "info", 29),
        (3, "zero_expected_revenue", "info", 29),
    ]


async def test_won_rule_is_skipped_without_sale_crm(
    client: OdooClient, crm: dict[tuple[str, str], Any]
) -> None:
    crm[("crm.lead", "fields_get")] = {}
    report = await data_crm_lead_integrity.data_crm_lead_integrity(client, now=NOW)
    assert report.scanned == 4
    assert "won_without_order" not in {f.rule for f in report.findings}


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, crm: dict[tuple[str, str], Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data_crm_lead_integrity, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool(
            "data_crm_lead_integrity", {"min_severity": "warning", "limit": 2}
        )
    assert result.structured_content is not None
    assert result.structured_content["check"] == "data_crm_lead_integrity"
    assert len(result.structured_content["findings"]) == 2
    assert result.structured_content["truncated"] is True


async def test_outcome_does_not_use_won_status(
    client: OdooClient, crm: dict[tuple[str, str], Any]
) -> None:
    domains: list[Any] = []

    def recording(args: list[Any], kwargs: dict[str, Any]) -> list[dict[str, Any]]:
        domains.append(args[0])
        return leads(args, kwargs)

    crm[("crm.lead", "search_read")] = recording
    await data_crm_lead_integrity.data_crm_lead_integrity(client, now=NOW)
    assert domains == [
        [
            ["type", "=", "opportunity"],
            "|",
            ["stage_id", "=", False],
            ["stage_id.is_won", "=", False],
        ],
        [["type", "=", "opportunity"], ["stage_id.is_won", "=", True]],
    ]
    assert "won_status" not in str(domains)
