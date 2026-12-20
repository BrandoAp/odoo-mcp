"""Which activities point to records or people that are gone?

A `mail.activity` row is an open activity (Odoo 18 archives it when it is done). It
points to its record through `res_model` and `res_id`, a loose reference that nothing
cleans up, and is assigned through `user_id`. This check finds activities whose record
was deleted or its model uninstalled, whose record is archived (`active = False`) or in
a closing state (cancelled orders, entries and payments, won opportunities), and
activities assigned to archived users. It does not look at due dates.
"""

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_datetime
from odoo_mcp.schemas.data_quality import DataQualityReport, Finding, Severity
from odoo_mcp.schemas.params import Positive
from odoo_mcp.tools._report import build_report, display, m2o_id, m2o_name

CHECK = "data_orphan_activities"
MODEL = "mail.activity"
FIELDS = ["res_model", "res_id", "res_name", "user_id", "activity_type_id", "create_date"]
ALL_RECORDS = {"context": {"active_test": False}}
# Standard states after which a record needs no follow-up, per model.
CLOSED: dict[str, tuple[list[Any], str]] = {
    "sale.order": (["state", "=", "cancel"], "the sales order is cancelled"),
    "account.move": (["state", "=", "cancel"], "the journal entry is cancelled"),
    "account.payment": (["state", "in", ["canceled", "rejected"]], "the payment is cancelled"),
    "crm.lead": (["stage_id.is_won", "=", True], "the opportunity is won"),
}

Problem = tuple[str, Severity, str]


async def _search(client: OdooClient, model: str, domain: list[Any]) -> set[int]:
    ids: list[int] = await client.execute_kw(model, "search", [domain], ALL_RECORDS)
    return set(ids)


async def _record_problems(
    client: OdooClient, ids_by_model: dict[str, set[int]]
) -> dict[tuple[str, int], Problem]:
    """The worst problem of each (model, id) the activities point to."""
    models = sorted(ids_by_model)
    known: list[dict[str, Any]] = await client.execute_kw(
        "ir.model", "search_read", [[["model", "in", models]]], {"fields": ["model"]}
    )
    with_active: list[dict[str, Any]] = await client.execute_kw(
        "ir.model.fields",
        "search_read",
        [[["model", "in", models], ["name", "=", "active"]]],
        {"fields": ["model"]},
    )
    installed = {row["model"] for row in known}
    archivable = {row["model"] for row in with_active}

    problems: dict[tuple[str, int], Problem] = {}
    for model, ids in ids_by_model.items():
        if model not in installed:
            for rid in ids:
                problems[model, rid] = ("missing_record", "critical", f"model {model} is gone")
            continue
        wanted = ["id", "in", sorted(ids)]
        if model in CLOSED:
            condition, reason = CLOSED[model]
            for rid in await _search(client, model, [wanted, condition]):
                problems[model, rid] = ("closed_record", "info", reason)
        if model in archivable:
            for rid in await _search(client, model, [wanted, ["active", "=", False]]):
                problems[model, rid] = ("archived_record", "warning", "the record is archived")
        for rid in ids - await _search(client, model, [wanted]):
            problems[model, rid] = ("missing_record", "critical", "the record was deleted")
    return problems


async def data_orphan_activities(
    client: OdooClient,
    min_severity: Severity = "info",
    limit: int = 100,
    now: datetime | None = None,
) -> DataQualityReport:
    now = now or datetime.now(UTC)
    activities: list[dict[str, Any]] = await client.execute_kw(
        MODEL, "search_read", [[]], {"fields": FIELDS}
    )
    ids_by_model: dict[str, set[int]] = defaultdict(set)
    for activity in activities:
        if activity["res_model"] and activity["res_id"]:
            ids_by_model[activity["res_model"]].add(activity["res_id"])
    user_ids = sorted({uid for a in activities if (uid := m2o_id(a["user_id"])) is not None})

    record_problems = await _record_problems(client, ids_by_model) if ids_by_model else {}
    inactive_users = (
        await _search(client, "res.users", [["id", "in", user_ids], ["active", "=", False]])
        if user_ids
        else set()
    )

    findings: list[Finding] = []
    for activity in activities:
        created = parse_datetime(activity["create_date"])
        target = f"{activity['res_model']},{activity['res_id']}"
        kind = m2o_name(activity["activity_type_id"]) or "Activity"
        problems: list[Problem] = []
        if (activity["res_model"], activity["res_id"]) in record_problems:
            rule, severity, reason = record_problems[activity["res_model"], activity["res_id"]]
            problems.append((rule, severity, f"{reason} ({target})"))
        if m2o_id(activity["user_id"]) in inactive_users:
            problems.append(
                (
                    "inactive_assignee",
                    "warning",
                    f"assigned to archived user {m2o_name(activity['user_id'])}",
                )
            )
        findings += [
            Finding(
                model=MODEL,
                record_id=activity["id"],
                record_name=f"{kind} on {display(activity['res_name'], target)}",
                rule=rule,
                severity=severity,
                detail=detail,
                age_days=(now - created).days if created else None,
            )
            for rule, severity, detail in problems
        ]
    return build_report(CHECK, len(activities), findings, min_severity, limit)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name=CHECK)
    async def data_orphan_activities_tool(
        min_severity: Severity = "info", limit: Positive = 100
    ) -> DataQualityReport:
        """Find open activities (mail.activity) that nobody can act on: the record they
        belong to was deleted or its model uninstalled (missing_record), is archived
        (archived_record) or is closed, such as a cancelled order, entry or payment or a
        won opportunity (closed_record); or they are assigned to an archived user
        (inactive_assignee). age_days is the activity's age. Findings are sorted by
        severity, then age."""
        return await data_orphan_activities(get_client(), min_severity, limit)
