import functools
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import crm_pipeline

NOW = datetime(2026, 11, 17, 14, 0, 0, tzinfo=UTC)


def lead(id: int, **extra: Any) -> dict[str, Any]:
    return {
        "id": id,
        "name": f"Opportunity {id}",
        "partner_id": [7, "Cliente"],
        "user_id": [3, "Jane"],
        "stage_id": [2, "Qualified"],
        "expected_revenue": 1000.0,
        "probability": 50.0,
        "activity_ids": [100 + id],
        "activity_date_deadline": "2026-11-20",
        "date_deadline": "2026-12-01",
        "write_date": "2026-11-10 10:00:00",
        "source_id": [1, "Web"],
        **extra,
    }


LEADS = [
    lead(1),  # healthy
    lead(2, activity_ids=[], activity_date_deadline=False, source_id=False),
    lead(
        3,
        user_id=[4, "John"],
        expected_revenue=2351.07,
        activity_date_deadline="2026-08-06",
        date_deadline="2026-03-31",
        write_date="2026-05-06 09:00:00",
    ),
    lead(4, user_id=False, stage_id=[5, "Lost"], probability=0.0, expected_revenue=0.0),
]


# Won: 10 has a confirmed order; 11 only a sent quotation.
WON = [
    {
        "id": 10,
        "name": "Won with sale",
        "partner_id": [7, "Cliente"],
        "user_id": [3, "Jane"],
        "expected_revenue": 500.0,
        "date_closed": "2026-10-01 10:00:00",
        "order_ids": [50, 51],
    },
    {
        "id": 11,
        "name": "Won without sale",
        "partner_id": [8, "Otro"],
        "user_id": [3, "Jane"],
        "expected_revenue": 2712.9,
        "date_closed": "2026-08-14 15:23:29",
        "order_ids": [52],
    },
]
ORDERS = [{"id": 50, "state": "sale"}, {"id": 51, "state": "cancel"}, {"id": 52, "state": "sent"}]


@pytest.fixture
def pipeline(odoo_results: dict[tuple[str, str], Any]) -> list[list[Any]]:
    domains: list[list[Any]] = []

    def respond(params: dict[str, Any]) -> httpx.Response:
        model, args = params["args"][3], params["args"][5]
        if model == "sale.order":
            result: Any = ORDERS
        else:
            domains.append(args[0])
            result = WON if ["stage_id.is_won", "=", True] in args[0] else LEADS
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": result})

    odoo_results[("object", "execute_kw")] = respond
    return domains


async def test_flags_problems_and_summarizes(client: OdooClient, pipeline: list[list[Any]]) -> None:
    report = await crm_pipeline.crm_pipeline_health(client, now=NOW)

    assert (report.open_opportunities, report.issues_count) == (4, 3)
    assert [(i.id, i.problems) for i in report.issues] == [
        (3, ["overdue_activity", "past_close_date", "stale"]),
        (2, ["no_activity", "no_source"]),
        (4, ["zero_probability"]),
    ]
    assert report.issues[0].days_without_update == 195
    assert report.problem_counts["stale"] == 1
    assert report.problem_counts["no_activity"] == 1
    jane = next(s for s in report.by_salesperson if s.salesperson == "Jane")
    assert (jane.open_opportunities, jane.with_problems, jane.expected_revenue) == (
        2,
        1,
        2000.0,
    )
    assert any(s.salesperson is None for s in report.by_salesperson)
    assert [(w.id, w.order_states) for w in report.won_without_sale] == [(11, ["sent"])]


async def test_stale_days_and_domain(client: OdooClient, pipeline: list[list[Any]]) -> None:
    report = await crm_pipeline.crm_pipeline_health(client, stale_days=5, limit=1, now=NOW)
    assert report.problem_counts["stale"] == 4
    assert len(report.issues) == 1
    assert [["type", "=", "opportunity"], ["stage_id.is_won", "=", False]] in pipeline


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, pipeline: list[list[Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(crm_pipeline, "get_client", lambda: client)
    # Fixed date: the count depends on how old the opportunities are.
    monkeypatch.setattr(
        crm_pipeline,
        "crm_pipeline_health",
        functools.partial(crm_pipeline.crm_pipeline_health, now=NOW),
    )
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("crm_pipeline_health")
    assert result.structured_content is not None
    assert result.structured_content["issues_count"] == 3
