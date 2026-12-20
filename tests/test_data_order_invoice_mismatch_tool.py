from datetime import UTC, datetime
from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import data_order_invoice_mismatch
from tests.conftest import by_model

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def line(
    order: int, ordered: float, delivered: float, invoiced: float, to_invoice: float = 0.0
) -> dict[str, Any]:
    return {
        "id": order * 10 + int(ordered),
        "order_id": [order, f"S{order:05d}"],
        "product_uom_qty": ordered,
        "qty_delivered": delivered,
        "qty_invoiced": invoiced,
        "qty_to_invoice": to_invoice,
    }


@pytest.fixture
def orders(odoo_results: dict[tuple[str, str], Any]) -> list[Any]:
    calls: list[Any] = []

    def lines(args: list[Any], _kwargs: dict[str, Any]) -> list[dict[str, Any]]:
        calls.append(args[0])
        return [
            line(1, 5, 5, 5),  # healthy
            line(2, 3, 3, 0, 3),  # delivered, nothing invoiced
            line(2, 4, 4, 0, 4),
            line(3, 2, 2, 4, -2),  # over-invoiced
            line(4, 1, 0, 0, 1),  # status says invoiced, quantity still open
        ]

    odoo_results[("object", "execute_kw")] = by_model(
        {
            ("sale.order", "search_count"): 12,
            ("sale.order.line", "search_read"): lines,
            ("sale.order", "read"): [
                {
                    "id": 2,
                    "name": "S00002",
                    "date_order": "2026-11-01 10:00:00",
                    "invoice_status": "to invoice",
                },
                {
                    "id": 3,
                    "name": "S00003",
                    "date_order": "2026-10-01 10:00:00",
                    "invoice_status": "to invoice",
                },
                {
                    "id": 4,
                    "name": "S00004",
                    "date_order": "2026-11-21 10:00:00",
                    "invoice_status": "invoiced",
                },
            ],
        }
    )
    return calls


async def test_flags_contradictions_per_order(client: OdooClient, orders: list[Any]) -> None:
    report = await data_order_invoice_mismatch.data_order_invoice_mismatch(client, now=NOW)
    assert report.scanned == 12
    assert [(f.record_id, f.rule, f.severity, f.age_days) for f in report.findings] == [
        (3, "over_invoiced", "critical", 60),
        (2, "delivered_not_invoiced", "warning", 29),
        (4, "invoiced_status_with_open_qty", "warning", 9),
    ]
    assert report.findings[1].detail == "2 line(s) delivered in full with nothing invoiced"


async def test_window_filters_on_order_date(client: OdooClient, orders: list[Any]) -> None:
    await data_order_invoice_mismatch.data_order_invoice_mismatch(
        client, confirmed_within_days=30, now=NOW
    )
    assert ["order_id.date_order", ">=", "2026-11-01 09:00:00"] in orders[0]


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, orders: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data_order_invoice_mismatch, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("data_order_invoice_mismatch", {"limit": 1})
    assert result.structured_content is not None
    assert result.structured_content["findings"][0]["rule"] == "over_invoiced"
