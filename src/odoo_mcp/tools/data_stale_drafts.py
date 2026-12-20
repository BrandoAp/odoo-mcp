"""Which payments and journal entries have been left in draft?

Reads `account.payment` and `account.move` in state `draft` created more than
`older_than_days` ago. Entries with automatic posting (`auto_post` other than `no`)
and a future `date` are waiting on purpose and are skipped. Moves that belong to a
stale draft payment (its `move_id`) are reported once, through the payment. A draft
dated on or before its company's lock date (`fiscalyear_lock_date` or
`hard_lock_date` on `res.company`) cannot be posted with that date, so it is critical.
"""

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
from odoo_mcp.schemas.data_quality import DataQualityReport, Finding, Severity
from odoo_mcp.schemas.params import Positive
from odoo_mcp.tools._report import build_report, m2o_id

CHECK = "data_stale_drafts"
DRAFT = ["state", "=", "draft"]
FIELDS = ["name", "date", "create_date", "company_id"]
LOCK_FIELDS = ["fiscalyear_lock_date", "hard_lock_date"]
LABELS = {"account.payment": "payment", "account.move": "journal entry"}


async def _lock_dates(client: OdooClient, company_ids: set[int]) -> dict[int, date]:
    if not company_ids:
        return {}
    rows: list[dict[str, Any]] = await client.execute_kw(
        "res.company", "read", [sorted(company_ids)], {"fields": LOCK_FIELDS}
    )
    locks = {}
    for row in rows:
        dates = [d for f in LOCK_FIELDS if (d := parse_date(row[f])) is not None]
        if dates:
            locks[row["id"]] = max(dates)
    return locks


def _finding(model: str, row: dict[str, Any], now: datetime, lock: date | None) -> Finding:
    label = LABELS[model]
    created = parse_datetime(row["create_date"])
    age = (now - created).days if created else None
    accounting_date = parse_date(row["date"])
    name = row["name"] if row["name"] and row["name"] != "/" else f"Draft {label} {row['id']}"
    severity: Severity
    if lock and accounting_date and accounting_date <= lock:
        rule, severity = "draft_before_lock_date", "critical"
        detail = (
            f"draft {label} dated {accounting_date.isoformat()}, on or before the "
            f"lock date {lock.isoformat()}: it cannot be posted with that date"
        )
    else:
        rule, severity = "stale_draft", "warning"
        detail = f"draft {label} created {age} days ago and never posted"
    return Finding(
        model=model,
        record_id=row["id"],
        record_name=name,
        rule=rule,
        severity=severity,
        detail=detail,
        age_days=age,
    )


async def data_stale_drafts(
    client: OdooClient,
    older_than_days: int = 14,
    min_severity: Severity = "info",
    limit: int = 100,
    now: datetime | None = None,
) -> DataQualityReport:
    now = now or datetime.now(UTC)
    stale = [DRAFT, ["create_date", "<", format_datetime(now - timedelta(days=older_than_days))]]
    payments: list[dict[str, Any]] = await client.execute_kw(
        "account.payment", "search_read", [stale], {"fields": [*FIELDS, "move_id"]}
    )
    moves: list[dict[str, Any]] = await client.execute_kw(
        "account.move", "search_read", [stale], {"fields": [*FIELDS, "auto_post"]}
    )
    payment_moves = {mid for p in payments if (mid := m2o_id(p["move_id"])) is not None}
    today = now.date()
    moves = [
        m
        for m in moves
        if m["id"] not in payment_moves
        and not (m["auto_post"] not in (False, "no") and (parse_date(m["date"]) or today) > today)
    ]

    rows = [("account.payment", p) for p in payments] + [("account.move", m) for m in moves]
    locks = await _lock_dates(client, {cid for _, r in rows if (cid := m2o_id(r["company_id"]))})
    findings = [
        _finding(model, row, now, locks.get(m2o_id(row["company_id"]) or 0)) for model, row in rows
    ]

    scanned = 0
    for model in LABELS:
        count: int = await client.execute_kw(model, "search_count", [[DRAFT]])
        scanned += count
    return build_report(CHECK, scanned, findings, min_severity, limit)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name=CHECK)
    async def data_stale_drafts_tool(
        older_than_days: Positive = 14,
        min_severity: Severity = "info",
        limit: Positive = 100,
    ) -> DataQualityReport:
        """Find payments (account.payment) and journal entries (account.move) still in
        draft more than `older_than_days` days after they were created (stale_draft).
        A draft dated on or before its company's lock date cannot be posted with that
        date (draft_before_lock_date, critical). Entries scheduled for automatic posting
        on a future date are skipped. `scanned` counts every draft payment and entry;
        age_days is the draft's age. Findings are sorted by severity, then age."""
        return await data_stale_drafts(get_client(), older_than_days, min_severity, limit)
