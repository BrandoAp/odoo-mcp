import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
import respx
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import uninvoiced_orders

NOW = datetime(2026, 11, 17, 14, 0, 0, tzinfo=UTC)


def order(id: int, **extra: Any) -> dict[str, Any]:
    return {
        "id": id,
        "name": f"S{id:05d}",
        "date_order": "2026-09-18 14:00:00",
        "partner_id": [7, "Acme Corp"],
        "user_id": [3, "Jane Smith"],
        "amount_untaxed": 1000.0,
        "amount_invoiced": 0.0,
        "invoice_ids": [],
        **extra,
    }


def line(order_id: int, amount: float, name: str = "[SRV-1] Consulting\nDetails") -> dict[str, Any]:
    return {
        "order_id": [order_id, f"S{order_id:05d}"],
        "product_id": [1, "[SRV-1] Consulting"],
        "name": name,
        "qty_to_invoice": 1.0,
        "untaxed_amount_to_invoice": amount,
    }


ORDERS = [
    order(1),
    order(2, amount_invoiced=800.0, invoice_ids=[50]),
]
LINES = [line(1, 600.0), line(1, 400.0), line(2, 200.0)]


@pytest.fixture
def sales_data(odoo_results: dict[tuple[str, str], Any]) -> None:
    def respond(params: dict[str, Any]) -> httpx.Response:
        rows = ORDERS if params["args"][3] == "sale.order" else LINES
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": rows})

    odoo_results[("object", "execute_kw")] = respond


async def test_classifies_and_totals_orders(client: OdooClient, sales_data: None) -> None:
    report = await uninvoiced_orders.list_uninvoiced_orders(client, now=NOW)

    assert report.totals["never_invoiced"].model_dump() == {
        "orders": 1,
        "pending_amount_untaxed": 1000.0,
    }
    assert report.totals["partially_invoiced"].orders == 1
    first, second = report.orders
    assert (first.name, first.category, first.days_open) == ("S00001", "never_invoiced", 60)
    assert first.pending_lines[0].description == "[SRV-1] Consulting"
    assert (second.category, second.amount_invoiced) == ("partially_invoiced", 800.0)


async def test_filters_by_age_and_limits_list(
    client: OdooClient, sales_data: None, mock_odoo: respx.Route
) -> None:
    report = await uninvoiced_orders.list_uninvoiced_orders(client, min_days=10, limit=1, now=NOW)
    assert (report.orders_count, len(report.orders)) == (2, 1)
    calls = [json.loads(c.request.content)["params"]["args"] for c in mock_odoo.calls]
    [order_domain] = [args[5][0] for args in calls if args[3:5] == ["sale.order", "search_read"]]
    assert ["date_order", "<", "2026-11-07 14:00:00"] in order_domain


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, sales_data: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(uninvoiced_orders, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("list_uninvoiced_orders")
    assert result.structured_content is not None
    assert result.structured_content["orders_count"] == 2
