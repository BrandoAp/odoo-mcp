from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import crm_win_loss

NOW = datetime(2026, 11, 18, 14, 0, 0, tzinfo=UTC)
JANE = [3, "Jane"]
REFERRAL = [1, "Referral"]


def lead(id: int, status: str, **extra: Any) -> dict[str, Any]:
    # Odoo 18 has no won_status: won is a won stage / 100% probability,
    # lost is an archived opportunity, pending is everything else.
    outcome = {
        "won": {"stage_id": [4, "Won"], "probability": 100.0, "active": True},
        "lost": {"stage_id": [2, "Qualified"], "probability": 0.0, "active": False},
        "pending": {"stage_id": [2, "Qualified"], "probability": 50.0, "active": True},
    }[status]
    return {
        "id": id,
        "name": f"Opportunity {id}",
        "user_id": JANE,
        "source_id": REFERRAL,
        **outcome,
        "lost_reason_id": False,
        "expected_revenue": 0.0,
        "create_date": "2026-10-01 10:00:00",
        "date_closed": False,
        "write_date": "2026-10-20 10:00:00",
        **extra,
    }


LEADS = [
    lead(1, "won", expected_revenue=1000.0, date_closed="2026-10-05 10:00:00"),  # 4 days
    lead(2, "won", expected_revenue=500.0, date_closed="2026-10-11 10:00:00", source_id=False),
    lead(3, "lost", lost_reason_id=[7, "No response from customer"]),
    lead(4, "lost", write_date="2026-11-01 09:00:00"),  # no reason
    lead(5, "pending", user_id=[8, "Prisila"]),
]


@pytest.fixture
def leads_data(odoo_results: dict[tuple[str, str], Any]) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def respond(params: dict[str, Any]) -> httpx.Response:
        if params["args"][3] == "crm.stage":
            return httpx.Response(
                200, json={"jsonrpc": "2.0", "result": [{"id": 4, "is_won": True}]}
            )
        calls.append(params)
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": LEADS})

    odoo_results[("object", "execute_kw")] = respond
    return calls


async def test_summarizes_wins_and_losses(
    client: OdooClient, leads_data: list[dict[str, Any]]
) -> None:
    report = await crm_win_loss.crm_win_loss_analysis(client, now=NOW)

    assert (report.won, report.lost, report.open) == (2, 2, 1)
    assert (report.win_rate, report.won_revenue, report.median_days_to_win) == (50.0, 1500.0, 7.0)
    jane = report.by_salesperson[0]
    assert (jane.name, jane.won, jane.lost, jane.win_rate) == ("Jane", 2, 2, 50.0)
    assert report.by_salesperson[1].win_rate is None  # no wins or losses
    assert [(g.name, g.won, g.lost) for g in report.by_source] == [
        ("Referral", 1, 2),
        ("No source", 1, 0),
    ]
    assert [(r.reason, r.count, r.share) for r in report.lost_reasons] == [
        ("No response from customer", 1, 50.0),
        ("No reason", 1, 50.0),
    ]
    assert report.lost_without_reason_count == 1
    assert report.lost_without_reason[0].closed_on == date(2026, 11, 1)  # from write_date
    kwargs = leads_data[0]["args"][6]
    assert kwargs["context"] == {"active_test": False}  # losing archives the opportunity


async def test_days_filters_by_closing_date(
    client: OdooClient, leads_data: list[dict[str, Any]]
) -> None:
    report = await crm_win_loss.crm_win_loss_analysis(client, days=30, now=NOW)
    # Won ones closed before the cutoff and the pending one was created before
    # it; both lost ones were archived inside the period.
    assert (report.won, report.lost, report.open) == (0, 2, 0)
    assert report.since == date(2026, 10, 19)


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, leads_data: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(crm_win_loss, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("crm_win_loss_analysis")
    assert result.structured_content is not None
    assert result.structured_content["win_rate"] == 50.0
