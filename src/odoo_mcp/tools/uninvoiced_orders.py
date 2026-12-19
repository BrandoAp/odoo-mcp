from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, format_datetime, get_client, parse_datetime
from odoo_mcp.schemas.params import NonNegative, Positive
from odoo_mcp.schemas.uninvoiced_orders import (
    Category,
    CategoryTotal,
    PendingLine,
    UninvoicedOrder,
    UninvoicedOrdersReport,
)

ORDER_FIELDS = [
    "name",
    "date_order",
    "partner_id",
    "user_id",
    "amount_untaxed",
    "amount_invoiced",
    "invoice_ids",
]
LINE_FIELDS = ["order_id", "product_id", "name", "qty_to_invoice", "untaxed_amount_to_invoice"]


def _name(many2one: list[Any] | Literal[False]) -> str | None:
    return many2one[1] if many2one else None


async def list_uninvoiced_orders(
    client: OdooClient, min_days: int = 30, limit: int = 30, now: datetime | None = None
) -> UninvoicedOrdersReport:
    now = now or datetime.now(UTC)
    orders = await client.execute_kw(
        "sale.order",
        "search_read",
        [
            [
                ["state", "=", "sale"],
                ["invoice_status", "=", "to invoice"],
                ["date_order", "<", format_datetime(now - timedelta(days=min_days))],
            ]
        ],
        {"fields": ORDER_FIELDS},
    )
    lines = await client.execute_kw(
        "sale.order.line",
        "search_read",
        [[["order_id", "in", [o["id"] for o in orders]], ["invoice_status", "=", "to invoice"]]],
        {"fields": LINE_FIELDS},
    )
    lines_by_order: dict[int, list[PendingLine]] = defaultdict(list)
    for line in lines:
        lines_by_order[line["order_id"][0]].append(
            PendingLine(
                product=_name(line["product_id"]),
                description=(line["name"] or "").split("\n")[0],
                quantity=line["qty_to_invoice"],
                amount_untaxed=line["untaxed_amount_to_invoice"],
            )
        )

    result: list[UninvoicedOrder] = []
    for order in orders:
        date_order = parse_datetime(order["date_order"])
        assert date_order is not None  # date_order is required
        pending = lines_by_order[order["id"]]
        result.append(
            UninvoicedOrder(
                id=order["id"],
                name=order["name"],
                category="partially_invoiced" if order["invoice_ids"] else "never_invoiced",
                date_order=date_order,
                days_open=(now - date_order).days,
                customer=_name(order["partner_id"]),
                salesperson=_name(order["user_id"]),
                amount_untaxed=order["amount_untaxed"],
                amount_invoiced=order["amount_invoiced"],
                pending_amount_untaxed=round(sum(line.amount_untaxed for line in pending), 2),
                pending_lines=pending,
            )
        )

    totals: dict[Category, CategoryTotal] = {}
    for category in ("never_invoiced", "partially_invoiced"):
        in_category = [o for o in result if o.category == category]
        totals[category] = CategoryTotal(
            orders=len(in_category),
            pending_amount_untaxed=round(sum(o.pending_amount_untaxed for o in in_category), 2),
        )
    result.sort(key=lambda o: o.pending_amount_untaxed, reverse=True)
    return UninvoicedOrdersReport(
        checked_at=now,
        min_days=min_days,
        totals=totals,
        orders_count=len(result),
        orders=result[:limit],
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="list_uninvoiced_orders")
    async def list_uninvoiced_orders_tool(
        min_days: NonNegative = 30, limit: Positive = 30
    ) -> UninvoicedOrdersReport:
        """List confirmed sales orders that still have an amount to invoice
        (invoice_status = "to invoice") and are older than `min_days` days. Classifies
        each order as never_invoiced (no invoice at all) or partially_invoiced and
        details the pending lines with their untaxed amount. Returns totals per category
        and at most `limit` orders, largest pending amount first."""
        return await list_uninvoiced_orders(get_client(), min_days, limit)
