"""Quotations by salesperson (sale.order).

Counts every sales order whatever its state, because in Odoo every order starts as a
quotation: draft (quotation), sent, sale (confirmed) and cancel. The salesperson is
`user_id`; who created it is `create_uid`. Amounts are untaxed. Conversion is confirmed
over non-cancelled. A pending quotation (draft or sent) is expired once its
`validity_date` has passed.
"""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import (
    OdooClient,
    format_datetime,
    get_client,
    parse_date,
    parse_datetime,
)
from odoo_mcp.schemas.params import Positive
from odoo_mcp.schemas.sales_quotations import (
    PendingQuotation,
    QuotationsReport,
    SalespersonQuotations,
    StateTotal,
)

ORDER_FIELDS = [
    "name",
    "partner_id",
    "user_id",
    "create_uid",
    "state",
    "amount_untaxed",
    "date_order",
    "validity_date",
    "create_date",
]
STATES = ("draft", "sent", "sale", "cancel")
PENDING = ("draft", "sent")
NO_SALESPERSON = "No salesperson"


def _summary(
    user: Any, orders: list[dict[str, Any]], today: date, limit: int
) -> SalespersonQuotations:
    by_state = {
        state: StateTotal(
            count=sum(o["state"] == state for o in orders),
            amount=round(sum(o["amount_untaxed"] for o in orders if o["state"] == state), 2),
        )
        for state in STATES
    }
    pending: list[PendingQuotation] = []
    for o in orders:
        if o["state"] not in PENDING:
            continue
        validity = parse_date(o["validity_date"])
        pending.append(
            PendingQuotation(
                id=o["id"],
                name=o["name"],
                customer=o["partner_id"][1] if o["partner_id"] else None,
                state=o["state"],
                amount_untaxed=o["amount_untaxed"],
                date_order=parse_datetime(o["date_order"]),
                validity_date=validity,
                expired=bool(validity and validity < today),
            )
        )
    pending.sort(key=lambda p: p.date_order or datetime.min.replace(tzinfo=UTC))
    decided = len(orders) - by_state["cancel"].count
    months = Counter(o["create_date"][:7] for o in orders)
    return SalespersonQuotations(
        user_id=user[0] if user else None,
        salesperson=user[1] if user else NO_SALESPERSON,
        total=len(orders),
        total_amount=round(sum(o["amount_untaxed"] for o in orders), 2),
        by_state=by_state,
        conversion_rate=round(by_state["sale"].count / decided * 100, 1) if decided else None,
        created_by_self=sum(
            bool(user and o["create_uid"] and o["create_uid"][0] == user[0]) for o in orders
        ),
        pending_count=len(pending),
        pending_amount=round(sum(p.amount_untaxed for p in pending), 2),
        expired_count=sum(p.expired for p in pending),
        by_month=dict(sorted(months.items())),
        pending=pending[:limit],
    )


async def sales_quotations_by_salesperson(
    client: OdooClient,
    salesperson: str | None = None,
    days: int | None = None,
    limit: int = 10,
    now: datetime | None = None,
) -> QuotationsReport:
    now = now or datetime.now(UTC)
    domain: list[Any] = []
    since = None
    if salesperson:
        domain.append(["user_id.name", "ilike", salesperson])
    if days is not None:
        cutoff = now - timedelta(days=days)
        since = cutoff.date()
        domain.append(["create_date", ">=", format_datetime(cutoff)])
    orders: list[dict[str, Any]] = await client.execute_kw(
        "sale.order", "search_read", [domain], {"fields": ORDER_FIELDS}
    )

    groups: dict[int | None, list[dict[str, Any]]] = defaultdict(list)
    users: dict[int | None, Any] = {}
    for order in orders:
        key = order["user_id"][0] if order["user_id"] else None
        groups[key].append(order)
        users[key] = order["user_id"] or None

    salespeople = [_summary(users[k], groups[k], now.date(), limit) for k in groups]
    salespeople.sort(key=lambda s: (-s.total, s.salesperson))
    return QuotationsReport(
        checked_at=now,
        since=since,
        salesperson_filter=salesperson,
        quotations=len(orders),
        salespeople=salespeople,
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="sales_quotations_by_salesperson")
    async def sales_quotations_by_salesperson_tool(
        salesperson: str | None = None, days: Positive | None = None, limit: Positive = 10
    ) -> QuotationsReport:
        """Count each salesperson's quotations (sale.order): total and untaxed amount
        per state (draft, sent, sale = confirmed, cancel), conversion rate (confirmed
        over non-cancelled), how many the salesperson created themselves, a breakdown by
        creation month and their pending quotations (draft or sent), flagging those past
        their validity date. `salesperson` filters by part of the salesperson's name;
        `days` limits to those created in the last N days (by default, all). Returns at
        most `limit` pending quotations per salesperson, oldest first."""
        return await sales_quotations_by_salesperson(get_client(), salesperson, days, limit)
