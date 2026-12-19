from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_date, parse_datetime
from odoo_mcp.schemas.crm_pipeline import (
    OpportunityIssue,
    PipelineHealthReport,
    PipelineProblem,
    SalespersonSummary,
    WonWithoutSale,
)
from odoo_mcp.schemas.params import Positive

LEAD_FIELDS = [
    "name",
    "partner_id",
    "user_id",
    "stage_id",
    "expected_revenue",
    "probability",
    "activity_ids",
    "activity_date_deadline",
    "date_deadline",
    "write_date",
    "source_id",
]
PROBLEMS: tuple[PipelineProblem, ...] = (
    "no_activity",
    "overdue_activity",
    "past_close_date",
    "stale",
    "zero_probability",
    "no_source",
)


def _name(many2one: list[Any] | Literal[False]) -> str | None:
    return many2one[1] if many2one else None


def _problems(lead: dict[str, Any], today: date, stale_before: datetime) -> list[PipelineProblem]:
    problems: list[PipelineProblem] = []
    next_activity = parse_date(lead["activity_date_deadline"])
    close_date = parse_date(lead["date_deadline"])
    last_update = parse_datetime(lead["write_date"])
    assert last_update is not None  # write_date is always set
    if not lead["activity_ids"]:
        problems.append("no_activity")
    elif next_activity and next_activity < today:
        problems.append("overdue_activity")
    if close_date and close_date < today:
        problems.append("past_close_date")
    if last_update < stale_before:
        problems.append("stale")
    if lead["probability"] == 0:
        problems.append("zero_probability")
    if not lead["source_id"]:
        problems.append("no_source")
    return problems


async def _won_without_sale(client: OdooClient) -> list[WonWithoutSale]:
    """Won opportunities without any confirmed sales order (state = sale)."""
    won = await client.execute_kw(
        "crm.lead",
        "search_read",
        [[["type", "=", "opportunity"], ["stage_id.is_won", "=", True]]],
        {
            "fields": [
                "name",
                "partner_id",
                "user_id",
                "expected_revenue",
                "date_closed",
                "order_ids",
            ]
        },
    )
    order_ids = sorted({oid for lead in won for oid in lead["order_ids"]})
    states = {
        o["id"]: o["state"]
        for o in await client.execute_kw("sale.order", "read", [order_ids], {"fields": ["state"]})
    }
    result = [
        WonWithoutSale(
            id=lead["id"],
            name=lead["name"],
            customer=_name(lead["partner_id"]),
            salesperson=_name(lead["user_id"]),
            expected_revenue=lead["expected_revenue"],
            closed_at=parse_datetime(lead["date_closed"]),
            order_states=sorted(states[oid] for oid in lead["order_ids"] if oid in states),
        )
        for lead in won
        if "sale" not in {states.get(oid) for oid in lead["order_ids"]}
    ]
    return sorted(result, key=lambda w: -w.expected_revenue)


async def crm_pipeline_health(
    client: OdooClient, stale_days: int = 30, limit: int = 50, now: datetime | None = None
) -> PipelineHealthReport:
    now = now or datetime.now(UTC)
    today = now.date()
    stale_before = now - timedelta(days=stale_days)
    leads = await client.execute_kw(
        "crm.lead",
        "search_read",
        [[["type", "=", "opportunity"], ["stage_id.is_won", "=", False]]],
        {"fields": LEAD_FIELDS},
    )

    issues: list[OpportunityIssue] = []
    summary: dict[str | None, SalespersonSummary] = {}
    for lead in leads:
        salesperson = _name(lead["user_id"])
        row = summary.setdefault(
            salesperson,
            SalespersonSummary(
                salesperson=salesperson, open_opportunities=0, with_problems=0, expected_revenue=0
            ),
        )
        row.open_opportunities += 1
        row.expected_revenue = round(row.expected_revenue + lead["expected_revenue"], 2)
        problems = _problems(lead, today, stale_before)
        if not problems:
            continue
        row.with_problems += 1
        last_update = parse_datetime(lead["write_date"])
        assert last_update is not None
        issues.append(
            OpportunityIssue(
                id=lead["id"],
                name=lead["name"],
                customer=_name(lead["partner_id"]),
                salesperson=salesperson,
                stage=_name(lead["stage_id"]),
                expected_revenue=lead["expected_revenue"],
                probability=lead["probability"],
                problems=problems,
                next_activity_date=parse_date(lead["activity_date_deadline"]),
                close_date=parse_date(lead["date_deadline"]),
                last_update=last_update,
                days_without_update=(now - last_update).days,
                source=_name(lead["source_id"]),
            )
        )

    issues.sort(key=lambda i: (-len(i.problems), -i.expected_revenue))
    return PipelineHealthReport(
        won_without_sale=await _won_without_sale(client),
        checked_at=now,
        stale_days=stale_days,
        open_opportunities=len(leads),
        problem_counts={p: sum(p in i.problems for i in issues) for p in PROBLEMS},
        by_salesperson=sorted(summary.values(), key=lambda s: -s.open_opportunities),
        issues_count=len(issues),
        issues=issues[:limit],
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="crm_pipeline_health")
    async def crm_pipeline_health_tool(
        stale_days: Positive = 30, limit: Positive = 50
    ) -> PipelineHealthReport:
        """Review the open CRM opportunities and flag those with problems: no planned
        activity (no_activity), overdue activity (overdue_activity), expected closing
        date in the past (past_close_date), no changes in more than `stale_days` days
        (stale), 0% probability but still open (zero_probability) and no source
        (no_source). Returns the count per problem, a summary per salesperson and at
        most `limit` opportunities, those with the most problems and revenue first.
        Separately, won_without_sale lists won opportunities without any confirmed
        sales order, with the states of their orders."""
        return await crm_pipeline_health(get_client(), stale_days, limit)
