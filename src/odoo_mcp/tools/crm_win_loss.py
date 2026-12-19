"""CRM wins and losses: conversion by salesperson and by source, and loss reasons.

Only opportunities count (`type = opportunity`), archived ones included, because losing
an opportunity in Odoo archives it. The outcome is `won_status` (won, lost, pending), a
computed field Odoo stores. Conversion is won over won plus lost. Time to win goes from
`create_date` to `date_closed`.

Odoo only sets `date_closed` when an opportunity is won: on lost ones it is almost
always empty, so their closing date is `write_date` (the last change, usually when it
was archived). With `days`, won ones are filtered by `date_closed`, lost ones by
`write_date` and open ones by `create_date`.
"""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from statistics import median
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import (
    OdooClient,
    format_datetime,
    get_client,
    parse_datetime,
)
from odoo_mcp.schemas.crm_win_loss import (
    LostReason,
    LostWithoutReason,
    WinLossGroup,
    WinLossReport,
)
from odoo_mcp.schemas.params import Positive

LEAD_FIELDS = [
    "name",
    "user_id",
    "source_id",
    "won_status",
    "lost_reason_id",
    "expected_revenue",
    "create_date",
    "date_closed",
    "write_date",
]
NO_SALESPERSON = "No salesperson"
NO_SOURCE = "No source"
NO_REASON = "No reason"


def _days_to_win(lead: dict[str, Any]) -> float | None:
    created = parse_datetime(lead["create_date"])
    closed = parse_datetime(lead["date_closed"])
    if lead["won_status"] != "won" or not created or not closed:
        return None
    return round((closed - created).total_seconds() / 86400, 1)


def _lost_on(lead: dict[str, Any]) -> date | None:
    """Loss date: date_closed if set, otherwise the last change."""
    closed = parse_datetime(lead["date_closed"] or lead["write_date"])
    return closed.date() if closed else None


def _rate(won: int, lost: int) -> float | None:
    return round(won / (won + lost) * 100, 1) if won + lost else None


def _median(values: list[float]) -> float | None:
    return round(median(values), 1) if values else None


def _group(name: str, leads: list[dict[str, Any]]) -> WinLossGroup:
    statuses = Counter(lead["won_status"] for lead in leads)
    won = [lead for lead in leads if lead["won_status"] == "won"]
    return WinLossGroup(
        name=name,
        won=statuses["won"],
        lost=statuses["lost"],
        open=statuses["pending"],
        win_rate=_rate(statuses["won"], statuses["lost"]),
        won_revenue=round(sum(lead["expected_revenue"] for lead in won), 2),
        median_days_to_win=_median([d for lead in won if (d := _days_to_win(lead)) is not None]),
    )


def _groups(leads: list[dict[str, Any]], field: str, empty: str) -> list[WinLossGroup]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for lead in leads:
        grouped[lead[field][1] if lead[field] else empty].append(lead)
    groups = [_group(name, rows) for name, rows in grouped.items()]
    return sorted(groups, key=lambda g: (-(g.won + g.lost + g.open), g.name))


async def crm_win_loss_analysis(
    client: OdooClient, days: int | None = None, limit: int = 30, now: datetime | None = None
) -> WinLossReport:
    now = now or datetime.now(UTC)
    domain: list[Any] = [["type", "=", "opportunity"]]
    since = None
    if days is not None:
        cutoff = format_datetime(now - timedelta(days=days))
        since = (now - timedelta(days=days)).date()
        domain += [
            "|",
            "|",
            "&",
            ["won_status", "=", "won"],
            ["date_closed", ">=", cutoff],
            "&",
            ["won_status", "=", "lost"],
            ["write_date", ">=", cutoff],
            "&",
            ["won_status", "=", "pending"],
            ["create_date", ">=", cutoff],
        ]
    leads: list[dict[str, Any]] = await client.execute_kw(
        "crm.lead",
        "search_read",
        [domain],
        {"fields": LEAD_FIELDS, "context": {"active_test": False}},
    )

    total = _group("total", leads)
    lost = [lead for lead in leads if lead["won_status"] == "lost"]
    reasons = Counter(
        lead["lost_reason_id"][1] if lead["lost_reason_id"] else NO_REASON for lead in lost
    )
    without_reason = sorted(
        (
            LostWithoutReason(
                id=lead["id"],
                name=lead["name"],
                salesperson=lead["user_id"][1] if lead["user_id"] else None,
                source=lead["source_id"][1] if lead["source_id"] else None,
                closed_on=_lost_on(lead),
            )
            for lead in lost
            if not lead["lost_reason_id"]
        ),
        key=lambda item: item.closed_on or date.min,
        reverse=True,
    )
    return WinLossReport(
        checked_at=now,
        since=since,
        won=total.won,
        lost=total.lost,
        open=total.open,
        win_rate=total.win_rate,
        won_revenue=total.won_revenue,
        median_days_to_win=total.median_days_to_win,
        by_salesperson=_groups(leads, "user_id", NO_SALESPERSON),
        by_source=_groups(leads, "source_id", NO_SOURCE),
        lost_reasons=[
            LostReason(reason=reason, count=count, share=round(count / len(lost) * 100, 1))
            for reason, count in reasons.most_common()
        ],
        lost_without_reason_count=len(without_reason),
        lost_without_reason=without_reason[:limit],
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="crm_win_loss_analysis")
    async def crm_win_loss_analysis_tool(
        days: Positive | None = None, limit: Positive = 30
    ) -> WinLossReport:
        """Analyze won, lost and open CRM opportunities: totals, win rate (won over won
        plus lost), expected revenue of won ones and median days to win, broken down by
        salesperson and by source. Includes loss reasons with their share and the lost
        opportunities without a recorded reason (at most `limit`, most recent first).
        With `days`, only those won or lost in the last N days and the open ones created
        in that period; by default, the whole history."""
        return await crm_win_loss_analysis(get_client(), days, limit)
