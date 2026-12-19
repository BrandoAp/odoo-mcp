"""Payments and journal entries left in draft (account).

- Payments (`account.payment`) in `draft`: never confirmed, so they neither move the
  bank nor pay their invoice.
- Entries and invoices (`account.move`) in `draft`. Those with automatic posting
  (`auto_post` other than `no`) and a future date are scheduled, such as deferred
  revenue entries: they are counted apart and are not a problem. If their date has
  passed and they are still draft, automatic posting did not happen (auto_post_overdue).
- Other drafts are a problem when created more than `min_days` days ago (stale_draft).
Separately, open activities on payments no longer in draft (for example a "new payment
received" to-do on a payment already processed) are leftovers.
"""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import (
    OdooClient,
    get_client,
    parse_date,
    parse_datetime,
)
from odoo_mcp.schemas.draft_entries import (
    DraftEntriesReport,
    DraftEntry,
    DraftGroup,
    DraftProblem,
    StaleActivity,
)
from odoo_mcp.schemas.params import NonNegative, Positive

PAYMENT_FIELDS = [
    "name",
    "date",
    "partner_id",
    "amount",
    "journal_id",
    "payment_type",
    "partner_type",
    "create_date",
    "create_uid",
]
MOVE_FIELDS = [
    "name",
    "ref",
    "move_type",
    "journal_id",
    "partner_id",
    "amount_total",
    "date",
    "auto_post",
    "create_date",
    "create_uid",
]
PROBLEMS: tuple[DraftProblem, ...] = ("auto_post_overdue", "stale_draft")


def _name(value: Any) -> str | None:
    return value[1] if value else None


async def draft_accounting_entries(
    client: OdooClient, min_days: int = 7, limit: int = 50, now: datetime | None = None
) -> DraftEntriesReport:
    now = now or datetime.now(UTC)
    today = now.date()
    stale_before = now - timedelta(days=min_days)
    payments: list[dict[str, Any]] = await client.execute_kw(
        "account.payment",
        "search_read",
        [[["state", "=", "draft"]]],
        {"fields": PAYMENT_FIELDS, "order": "create_date asc"},
    )
    moves: list[dict[str, Any]] = await client.execute_kw(
        "account.move",
        "search_read",
        [[["state", "=", "draft"]]],
        {"fields": MOVE_FIELDS, "order": "create_date asc"},
    )
    activities: list[dict[str, Any]] = await client.execute_kw(
        "mail.activity",
        "search_read",
        [[["res_model", "=", "account.payment"]]],
        {"fields": ["res_id", "summary", "user_id", "date_deadline"], "order": "date_deadline"},
    )

    entries: list[DraftEntry] = []
    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    for p in payments:
        created = parse_datetime(p["create_date"])
        kind = f"payment_{p['payment_type']}_{p['partner_type']}"
        groups[(kind, p["journal_id"][1])].append(p["amount"])
        if created and created < stale_before:
            entries.append(
                DraftEntry(
                    kind="payment",
                    id=p["id"],
                    reference=p["name"] or None,
                    move_type=kind,
                    journal=p["journal_id"][1],
                    partner=_name(p["partner_id"]),
                    amount=p["amount"],
                    date=parse_date(p["date"]),
                    created_at=created,
                    created_by=_name(p["create_uid"]),
                    days_old=(now - created).days,
                    problem="stale_draft",
                )
            )

    scheduled: list[float] = []
    for m in moves:
        day = parse_date(m["date"])
        created = parse_datetime(m["create_date"])
        if m["auto_post"] != "no":
            if day and day >= today:
                scheduled.append(m["amount_total"])
                continue
            problem: DraftProblem = "auto_post_overdue"
        elif created and created < stale_before:
            problem = "stale_draft"
        else:
            groups[(m["move_type"], m["journal_id"][1])].append(m["amount_total"])
            continue
        groups[(m["move_type"], m["journal_id"][1])].append(m["amount_total"])
        entries.append(
            DraftEntry(
                kind="move",
                id=m["id"],
                reference=m["name"] or m["ref"] or None,
                move_type=m["move_type"],
                journal=m["journal_id"][1],
                partner=_name(m["partner_id"]),
                amount=m["amount_total"],
                date=day,
                created_at=created,
                created_by=_name(m["create_uid"]),
                days_old=(now - created).days if created else 0,
                problem=problem,
            )
        )

    stale_activities: list[StaleActivity] = []
    payment_ids = sorted({a["res_id"] for a in activities})
    if payment_ids:
        states = {
            p["id"]: p
            for p in await client.execute_kw(
                "account.payment",
                "search_read",
                [[["id", "in", payment_ids], ["state", "!=", "draft"]]],
                {"fields": ["name", "state"], "context": {"active_test": False}},
            )
        }
        stale_activities = [
            StaleActivity(
                id=a["id"],
                summary=a["summary"] or None,
                payment=states[a["res_id"]]["name"],
                payment_state=states[a["res_id"]]["state"],
                assigned_to=_name(a["user_id"]),
                deadline=parse_date(a["date_deadline"]),
            )
            for a in activities
            if a["res_id"] in states
        ]

    entries.sort(key=lambda e: (-e.days_old, e.id))
    by_type = sorted(
        (
            DraftGroup(move_type=t, journal=j, count=len(a), amount=round(sum(a), 2))
            for (t, j), a in groups.items()
        ),
        key=lambda g: (-g.count, g.move_type, g.journal),
    )
    return DraftEntriesReport(
        checked_at=now,
        min_days=min_days,
        draft_payments=len(payments),
        draft_payments_amount=round(sum(p["amount"] for p in payments), 2),
        draft_moves=len(moves),
        scheduled_count=len(scheduled),
        scheduled_amount=round(sum(scheduled), 2),
        problem_counts={p: sum(e.problem == p for e in entries) for p in PROBLEMS},
        by_type=by_type,
        entries_count=len(entries),
        entries=entries[:limit],
        stale_payment_activities_count=len(stale_activities),
        stale_payment_activities=stale_activities[:limit],
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="draft_accounting_entries")
    async def draft_accounting_entries_tool(
        min_days: NonNegative = 7, limit: Positive = 50
    ) -> DraftEntriesReport:
        """Find payments and journal entries left in draft. Draft payments neither
        move the bank nor pay their invoice; draft vendor bills and entries do not count
        in the books. Flags those created more than `min_days` days ago (stale_draft)
        and those with automatic posting whose date passed without posting
        (auto_post_overdue). Scheduled entries with a future date, such as deferred
        revenue, are counted apart because they are normal. Groups drafts by type and
        journal, and lists open activities on payments no longer in draft, which are
        leftovers. At most `limit` rows per list, oldest first."""
        return await draft_accounting_entries(get_client(), min_days, limit)
