import functools
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import draft_entries as tool

NOW = datetime(2026, 12, 9, 15, 0, 0, tzinfo=UTC)
BANK = [15, "Demo Bank"]


def move(id: int, move_type: str, date_: str, auto_post: str, created: str, amount: float) -> Any:
    return {
        "id": id,
        "name": False,
        "ref": f"Ref {id}",
        "move_type": move_type,
        "journal_id": [3, "Vendor Bills" if move_type == "in_invoice" else "Misc"],
        "partner_id": False,
        "amount_total": amount,
        "date": date_,
        "auto_post": auto_post,
        "create_date": created,
        "create_uid": [2, "OdooBot"],
    }


PAYMENTS = [
    {
        "id": 8300,
        "name": False,
        "date": "2026-01-23",
        "partner_id": [382, "Acme Corp"],
        "amount": 2374.0,
        "journal_id": BANK,
        "payment_type": "inbound",
        "partner_type": "customer",
        "create_date": "2026-01-23 02:29:12",
        "create_uid": [4, "Public user"],
    },
    {
        "id": 9000,
        "name": False,
        "date": "2026-12-08",
        "partner_id": False,
        "amount": 50.0,
        "journal_id": BANK,
        "payment_type": "outbound",
        "partner_type": "supplier",
        "create_date": "2026-12-08 10:00:00",
        "create_uid": [12, "Laura"],
    },
]
MOVES = [
    # Scheduled deferral: normal.
    move(1, "entry", "2026-12-31", "at_date", "2026-02-23 21:19:41", 17.52),
    # Automatic posting with a past date: it never posted.
    move(2, "entry", "2026-12-01", "at_date", "2026-02-23 21:19:41", 20.0),
    # Old draft vendor bill.
    move(3, "in_invoice", "2026-04-30", "no", "2026-04-30 12:00:00", 1500.0),
    # Recent draft: not a problem yet.
    move(4, "in_invoice", "2026-12-07", "no", "2026-12-07 12:00:00", 117.6),
]
ACTIVITIES = [
    {
        "id": 318,
        "res_id": 10295,
        "summary": "New payment received",
        "user_id": [2, "Administrator"],
        "date_deadline": "2026-03-06",
    },
    {"id": 400, "res_id": 8300, "summary": False, "user_id": False, "date_deadline": False},
]


@pytest.fixture
def odoo(odoo_results: dict[tuple[str, str], Any]) -> list[Any]:
    calls: list[Any] = []

    def respond(params: dict[str, Any]) -> httpx.Response:
        model, _method, args = params["args"][3:6]
        calls.append((model, args))
        if model == "account.payment":
            domain = args[0]
            processed = [{"id": 10295, "name": "PBNK/2026/00007", "state": "paid"}]
            result: Any = processed if ["state", "!=", "draft"] in domain else PAYMENTS
        else:
            result = {"account.move": MOVES, "mail.activity": ACTIVITIES}[model]
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": result})

    odoo_results[("object", "execute_kw")] = respond
    return calls


async def test_separates_scheduled_from_stale_drafts(client: OdooClient, odoo: list[Any]) -> None:
    report = await tool.draft_accounting_entries(client, now=NOW)

    assert (report.draft_payments, report.draft_payments_amount) == (2, 2424.0)
    assert (report.draft_moves, report.scheduled_count, report.scheduled_amount) == (4, 1, 17.52)
    assert report.problem_counts == {"auto_post_overdue": 1, "stale_draft": 2}
    assert [(e.kind, e.id, e.problem) for e in report.entries] == [
        ("payment", 8300, "stale_draft"),
        ("move", 2, "auto_post_overdue"),
        ("move", 3, "stale_draft"),
    ]
    assert report.entries[0].date == date(2026, 1, 23)
    groups = {(g.move_type, g.journal): (g.count, g.amount) for g in report.by_type}
    assert groups[("in_invoice", "Vendor Bills")] == (2, 1617.6)
    assert groups[("payment_inbound_customer", "Demo Bank")] == (1, 2374.0)
    assert [(a.id, a.payment, a.payment_state) for a in report.stale_payment_activities] == [
        (318, "PBNK/2026/00007", "paid")
    ]


async def test_min_days_and_limit(client: OdooClient, odoo: list[Any]) -> None:
    report = await tool.draft_accounting_entries(client, min_days=1, limit=1, now=NOW)

    assert report.entries_count == 5
    assert len(report.entries) == 1


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, odoo: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tool, "get_client", lambda: client)
    monkeypatch.setattr(
        tool,
        "draft_accounting_entries",
        functools.partial(tool.draft_accounting_entries, now=NOW),
    )
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("draft_accounting_entries")
    assert result.structured_content is not None
    assert result.structured_content["entries_count"] == 3
