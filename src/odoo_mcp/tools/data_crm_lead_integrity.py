"""Which opportunities have incomplete or inconsistent data?

Reads `crm.lead` records of type `opportunity`. The outcome comes from fields every
Odoo version has, not from `won_status`: an opportunity is won when its stage is a won
stage (`stage_id.is_won`), and lost ones are archived (`active = False`), so the
default active filter leaves them out. Open ones are active and not in a won stage
(or have no stage). Each open opportunity is checked for the fields Odoo's own pipeline relies
on: `user_id`, `partner_id`, `activity_ids`, `date_deadline` (a `date`, "Expected
Closing") and `expected_revenue`. When `sale_crm` is installed (`order_ids` exists on
`crm.lead`), won opportunities that are still active and have no sales order at all
are flagged too.
"""

from datetime import UTC, datetime
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_date, parse_datetime
from odoo_mcp.schemas.data_quality import DataQualityReport, Finding, Severity
from odoo_mcp.schemas.params import Positive
from odoo_mcp.tools._report import build_report, display

CHECK = "data_crm_lead_integrity"
MODEL = "crm.lead"
OPEN_FIELDS = [
    "name",
    "user_id",
    "partner_id",
    "activity_ids",
    "date_deadline",
    "expected_revenue",
    "create_date",
]
OPPORTUNITY = ["type", "=", "opportunity"]
WON = ["stage_id.is_won", "=", True]
# Not in a won stage; a lead without a stage is open too.
NOT_WON = ["|", ["stage_id", "=", False], ["stage_id.is_won", "=", False]]


def _open_findings(lead: dict[str, Any], now: datetime) -> list[Finding]:
    created = parse_datetime(lead["create_date"])
    age = (now - created).days if created else None
    checks: list[tuple[bool, str, Severity, str]] = [
        (not lead["user_id"], "no_salesperson", "warning", "no salesperson is assigned"),
        (not lead["partner_id"], "no_customer", "warning", "not linked to a customer"),
        (not lead["activity_ids"], "no_next_activity", "info", "no activity is planned"),
        (
            not lead["expected_revenue"],
            "zero_expected_revenue",
            "info",
            "expected revenue is zero",
        ),
    ]
    findings = [
        Finding(
            model=MODEL,
            record_id=lead["id"],
            record_name=display(lead["name"], f"Opportunity {lead['id']}"),
            rule=rule,
            severity=severity,
            detail=detail,
            age_days=age,
        )
        for failed, rule, severity, detail in checks
        if failed
    ]
    deadline = parse_date(lead["date_deadline"])
    if deadline and deadline < now.date():
        findings.append(
            Finding(
                model=MODEL,
                record_id=lead["id"],
                record_name=display(lead["name"], f"Opportunity {lead['id']}"),
                rule="past_expected_close",
                severity="warning",
                detail=f"expected closing date {deadline.isoformat()} has passed",
                age_days=(now.date() - deadline).days,
            )
        )
    return findings


async def _won_without_order(client: OdooClient, now: datetime) -> tuple[int, list[Finding]]:
    fields: dict[str, Any] = await client.execute_kw(
        MODEL, "fields_get", [["order_ids"]], {"attributes": ["type"]}
    )
    if "order_ids" not in fields:
        return 0, []  # sale_crm is not installed
    won: list[dict[str, Any]] = await client.execute_kw(
        MODEL,
        "search_read",
        [[OPPORTUNITY, WON]],
        {"fields": ["name", "order_ids", "date_closed"]},
    )
    findings = []
    for lead in won:
        if lead["order_ids"]:
            continue
        closed = parse_datetime(lead["date_closed"])
        findings.append(
            Finding(
                model=MODEL,
                record_id=lead["id"],
                record_name=display(lead["name"], f"Opportunity {lead['id']}"),
                rule="won_without_order",
                severity="warning",
                detail="won and still active, but no sales order is linked to it",
                age_days=(now - closed).days if closed else None,
            )
        )
    return len(won), findings


async def data_crm_lead_integrity(
    client: OdooClient,
    min_severity: Severity = "info",
    limit: int = 100,
    now: datetime | None = None,
) -> DataQualityReport:
    now = now or datetime.now(UTC)
    leads: list[dict[str, Any]] = await client.execute_kw(
        MODEL,
        "search_read",
        [[OPPORTUNITY, *NOT_WON]],
        {"fields": OPEN_FIELDS},
    )
    findings = [f for lead in leads for f in _open_findings(lead, now)]
    won_count, won_findings = await _won_without_order(client, now)
    return build_report(CHECK, len(leads) + won_count, findings + won_findings, min_severity, limit)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name=CHECK)
    async def data_crm_lead_integrity_tool(
        min_severity: Severity = "info", limit: Positive = 100
    ) -> DataQualityReport:
        """Find opportunities (crm.lead) with incomplete or inconsistent data. Open
        opportunities: no salesperson (no_salesperson), no customer (no_customer), no
        planned activity (no_next_activity), an expected closing date in the past
        (past_expected_close, age_days counts the days since), zero expected revenue
        (zero_expected_revenue). With sale_crm installed, won opportunities still active
        without any sales order (won_without_order). Findings are sorted by severity,
        then age."""
        return await data_crm_lead_integrity(get_client(), min_severity, limit)
