from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_datetime
from odoo_mcp.schemas.crons import CronIssue, CronReport
from odoo_mcp.schemas.params import NonNegative

CRON_FIELDS = [
    "cron_name",
    "nextcall",
    "lastcall",
    "interval_number",
    "interval_type",
    "failure_count",
    "first_failure_date",
]


def _issue(cron: dict[str, Any], now: datetime, overdue_after: timedelta) -> CronIssue | None:
    nextcall = parse_datetime(cron["nextcall"])
    assert nextcall is not None  # nextcall is required on ir.cron
    delay = now - nextcall
    problems: list[Literal["failing", "overdue"]] = []
    if cron["failure_count"] > 0:
        problems.append("failing")
    if delay > overdue_after:
        problems.append("overdue")
    if not problems:
        return None
    return CronIssue(
        id=cron["id"],
        name=cron["cron_name"],
        problems=problems,
        interval=f"{cron['interval_number']} {cron['interval_type']}",
        lastcall=parse_datetime(cron["lastcall"]),
        nextcall=nextcall,
        minutes_overdue=max(0, int(delay.total_seconds() // 60)),
        failure_count=cron["failure_count"],
        first_failure_date=parse_datetime(cron["first_failure_date"]),
    )


async def list_cron_issues(
    client: OdooClient, overdue_minutes: int = 30, now: datetime | None = None
) -> CronReport:
    now = now or datetime.now(UTC)
    crons = await client.execute_kw(
        "ir.cron", "search_read", [[["active", "=", True]]], {"fields": CRON_FIELDS}
    )
    overdue_after = timedelta(minutes=overdue_minutes)
    issues = [i for c in crons if (i := _issue(c, now, overdue_after)) is not None]
    issues.sort(key=lambda i: (-i.failure_count, -i.minutes_overdue))
    return CronReport(checked_at=now, active_crons=len(crons), issues=issues)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="list_cron_issues")
    async def list_cron_issues_tool(overdue_minutes: NonNegative = 30) -> CronReport:
        """List Odoo's active scheduled actions (ir.cron) that are failing
        (failure_count > 0) or overdue (their next run was due more than
        `overdue_minutes` minutes ago). An empty list means they all work."""
        return await list_cron_issues(get_client(), overdue_minutes)
