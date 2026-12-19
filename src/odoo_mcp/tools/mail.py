from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, format_datetime, get_client, parse_datetime
from odoo_mcp.schemas.mail import MailProblem, MailReport
from odoo_mcp.schemas.params import NonNegative, Positive

MAIL_FIELDS = [
    "create_date",
    "scheduled_date",
    "subject",
    "email_from",
    "email_to",
    "failure_type",
    "failure_reason",
    "model",
    "res_id",
]
MAX_REASON_LENGTH = 500


def _problem(mail: dict[str, Any]) -> MailProblem:
    created_at = parse_datetime(mail["create_date"])
    assert created_at is not None  # create_date is always set
    reason = mail["failure_reason"] or None
    return MailProblem(
        id=mail["id"],
        created_at=created_at,
        scheduled_date=parse_datetime(mail["scheduled_date"]),
        subject=mail["subject"] or "",
        email_from=mail["email_from"] or "",
        email_to=mail["email_to"] or "",
        failure_type=mail["failure_type"] or None,
        failure_reason=reason[:MAX_REASON_LENGTH] if reason else None,
        model=mail["model"] or None,
        res_id=mail["res_id"] or None,
    )


async def _count_and_read(
    client: OdooClient, domain: list[Any], limit: int
) -> tuple[int, list[MailProblem]]:
    count: int = await client.execute_kw("mail.mail", "search_count", [domain])
    rows = await client.execute_kw(
        "mail.mail",
        "search_read",
        [domain],
        {"fields": MAIL_FIELDS, "order": "create_date desc", "limit": limit},
    )
    return count, [_problem(row) for row in rows]


async def list_mail_failures(
    client: OdooClient,
    lookback_hours: int = 168,
    stuck_minutes: int = 30,
    limit: int = 20,
    now: datetime | None = None,
) -> MailReport:
    now = now or datetime.now(UTC)
    failed_domain = [
        ["state", "=", "exception"],
        ["create_date", ">=", format_datetime(now - timedelta(hours=lookback_hours))],
    ]
    # Stuck: still queued although it should have been sent already.
    stuck_domain = [
        ["state", "=", "outgoing"],
        ["create_date", "<", format_datetime(now - timedelta(minutes=stuck_minutes))],
        "|",
        ["scheduled_date", "=", False],
        ["scheduled_date", "<=", format_datetime(now)],
    ]
    failed_count, failed = await _count_and_read(client, failed_domain, limit)
    stuck_count, stuck = await _count_and_read(client, stuck_domain, limit)
    return MailReport(
        checked_at=now,
        failed_count=failed_count,
        stuck_count=stuck_count,
        failed=failed,
        stuck=stuck,
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="list_mail_failures")
    async def list_mail_failures_tool(
        lookback_hours: Positive = 168, stuck_minutes: NonNegative = 30, limit: Positive = 20
    ) -> MailReport:
        """List Odoo's outgoing emails (mail.mail) with problems: those that failed in
        the last `lookback_hours` hours and those still queued more than `stuck_minutes`
        minutes after they were due. Returns the totals and at most `limit` recent
        examples of each kind, with the failure reason and the source record."""
        return await list_mail_failures(get_client(), lookback_hours, stuck_minutes, limit)
