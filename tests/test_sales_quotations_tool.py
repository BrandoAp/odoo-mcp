from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import sales_quotations

NOW = datetime(2026, 11, 18, 14, 0, 0, tzinfo=UTC)
ALICE = [8, "Alice Seller"]
BOB = [9, "Bob Seller"]


def order(id: int, user: Any, state: str, amount: float, **extra: Any) -> dict[str, Any]:
    return {
        "id": id,
        "name": f"S{id:05d}",
        "partner_id": [100 + id, f"Cliente {id}"],
        "user_id": user,
        "create_uid": user or [2, "Administrator"],
        "state": state,
        "amount_untaxed": amount,
        "date_order": f"2026-{id:02d}-05 10:00:00",
        "validity_date": "2026-12-31",
        "create_date": f"2026-{id:02d}-05 10:00:00",
        **extra,
    }


ORDERS = [
    order(1, ALICE, "sent", 1000.0, validity_date="2026-02-01"),  # expired
    order(2, ALICE, "draft", 500.0, create_uid=[2, "Administrator"]),
    order(3, ALICE, "sale", 300.0),
    order(4, ALICE, "cancel", 200.0),
    order(5, BOB, "sale", 700.0),
    order(6, False, "draft", 50.0),
]


@pytest.fixture
def orders_data(odoo_results: dict[tuple[str, str], Any]) -> list[list[Any]]:
    domains: list[list[Any]] = []

    def respond(params: dict[str, Any]) -> httpx.Response:
        domains.append(params["args"][5][0])
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": ORDERS})

    odoo_results[("object", "execute_kw")] = respond
    return domains


async def test_summarizes_quotations_by_salesperson(
    client: OdooClient, orders_data: list[list[Any]]
) -> None:
    report = await sales_quotations.sales_quotations_by_salesperson(client, now=NOW)

    assert report.quotations == 6
    assert [(s.salesperson, s.total) for s in report.salespeople] == [
        ("Alice Seller", 4),
        ("Bob Seller", 1),
        ("No salesperson", 1),
    ]
    ana = report.salespeople[0]
    assert ana.by_state["sent"].count == 1 and ana.by_state["cancel"].amount == 200.0
    assert (ana.total_amount, ana.conversion_rate, ana.created_by_self) == (2000.0, 33.3, 3)
    assert (ana.pending_count, ana.pending_amount, ana.expired_count) == (2, 1500.0, 1)
    assert [(p.name, p.expired) for p in ana.pending] == [("S00001", True), ("S00002", False)]
    assert ana.pending[0].validity_date == date(2026, 2, 1)
    assert ana.by_month == {"2026-01": 1, "2026-02": 1, "2026-03": 1, "2026-04": 1}
    assert report.salespeople[2].user_id is None
    assert orders_data == [[]]


async def test_filters_by_salesperson_and_days(
    client: OdooClient, orders_data: list[list[Any]]
) -> None:
    report = await sales_quotations.sales_quotations_by_salesperson(
        client, salesperson="ana", days=30, limit=1, now=NOW
    )
    assert orders_data[0] == [
        ["user_id.name", "ilike", "ana"],
        ["create_date", ">=", "2026-10-19 14:00:00"],
    ]
    assert report.since == date(2026, 10, 19)
    assert len(report.salespeople[0].pending) == 1


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, orders_data: list[list[Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sales_quotations, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool(
            "sales_quotations_by_salesperson", {"salesperson": "Alice"}
        )
    assert result.structured_content is not None
    assert result.structured_content["salesperson_filter"] == "Alice"
