"""Which confirmed sales orders have invoicing that contradicts their state?

On `sale.order.line`, Odoo keeps `product_uom_qty` (ordered), `qty_delivered`,
`qty_invoiced` and the stored `qty_to_invoice`, which it derives from the product's
invoicing policy (ordered or delivered quantities). `sale.order.invoice_status` is
computed from the lines. This check reads the lines of orders in state `sale` and
flags contradictions between those numbers, one finding per order and rule.
"""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, format_datetime, get_client, parse_datetime
from odoo_mcp.schemas.data_quality import DataQualityReport, Finding, Severity
from odoo_mcp.schemas.params import Positive
from odoo_mcp.tools._report import build_report, display, m2o_id

CHECK = "data_order_invoice_mismatch"
MODEL = "sale.order"
LINE_FIELDS = ["order_id", "product_uom_qty", "qty_delivered", "qty_invoiced", "qty_to_invoice"]
EPSILON = 1e-6
RULES: dict[str, tuple[Severity, str]] = {
    "over_invoiced": ("critical", "invoiced more than was ordered or delivered"),
    "delivered_not_invoiced": ("warning", "delivered in full with nothing invoiced"),
    "invoiced_status_with_open_qty": (
        "warning",
        "marked fully invoiced, but still has quantities to invoice",
    ),
}


def _line_rules(line: dict[str, Any]) -> list[str]:
    ordered, delivered = line["product_uom_qty"], line["qty_delivered"]
    invoiced = line["qty_invoiced"]
    rules = []
    if invoiced > max(ordered, delivered) + EPSILON:
        rules.append("over_invoiced")
    if ordered > 0 and delivered >= ordered - EPSILON and abs(invoiced) < EPSILON:
        rules.append("delivered_not_invoiced")
    return rules


async def data_order_invoice_mismatch(
    client: OdooClient,
    confirmed_within_days: int = 365,
    min_severity: Severity = "info",
    limit: int = 100,
    now: datetime | None = None,
) -> DataQualityReport:
    now = now or datetime.now(UTC)
    since = ["date_order", ">=", format_datetime(now - timedelta(days=confirmed_within_days))]
    confirmed = [["state", "=", "sale"], since]
    scanned: int = await client.execute_kw(MODEL, "search_count", [confirmed])
    lines: list[dict[str, Any]] = await client.execute_kw(
        "sale.order.line",
        "search_read",
        [
            [
                ["order_id.state", "=", "sale"],
                ["order_id." + since[0], *since[1:]],
                ["display_type", "=", False],
                "|",
                "|",
                ["qty_delivered", ">", 0],
                ["qty_invoiced", "!=", 0],
                ["qty_to_invoice", "!=", 0],
            ]
        ],
        {"fields": LINE_FIELDS},
    )
    hits: dict[tuple[int, str], int] = defaultdict(int)
    open_qty: set[int] = set()
    for line in lines:
        order_id = m2o_id(line["order_id"])
        if order_id is None:
            continue
        for rule in _line_rules(line):
            hits[order_id, rule] += 1
        if abs(line["qty_to_invoice"]) > EPSILON:
            open_qty.add(order_id)

    orders: list[dict[str, Any]] = []
    order_ids = sorted({oid for oid, _ in hits} | open_qty)
    if order_ids:
        orders = await client.execute_kw(
            MODEL, "read", [order_ids], {"fields": ["name", "date_order", "invoice_status"]}
        )
    findings: list[Finding] = []
    for order in orders:
        if order["invoice_status"] == "invoiced" and order["id"] in open_qty:
            hits[order["id"], "invoiced_status_with_open_qty"] += 1
        confirmed_at = parse_datetime(order["date_order"])
        for rule, (severity, meaning) in RULES.items():
            count = hits.get((order["id"], rule), 0)
            if not count:
                continue
            detail = meaning if rule.startswith("invoiced_status") else f"{count} line(s) {meaning}"
            findings.append(
                Finding(
                    model=MODEL,
                    record_id=order["id"],
                    record_name=display(order["name"], f"Order {order['id']}"),
                    rule=rule,
                    severity=severity,
                    detail=detail,
                    age_days=(now - confirmed_at).days if confirmed_at else None,
                )
            )
    return build_report(CHECK, scanned, findings, min_severity, limit)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name=CHECK)
    async def data_order_invoice_mismatch_tool(
        confirmed_within_days: Positive = 365,
        min_severity: Severity = "info",
        limit: Positive = 100,
    ) -> DataQualityReport:
        """Find confirmed sales orders (sale.order in state sale, ordered in the last
        `confirmed_within_days` days) whose invoicing contradicts their lines: lines
        invoiced beyond the ordered and delivered quantity (over_invoiced), lines
        delivered in full with nothing invoiced (delivered_not_invoiced), or an order
        marked fully invoiced that still has quantities to invoice
        (invoiced_status_with_open_qty). One finding per order and rule; age_days is the
        order's age. Findings are sorted by severity, then age."""
        return await data_order_invoice_mismatch(
            get_client(), confirmed_within_days, min_severity, limit
        )
