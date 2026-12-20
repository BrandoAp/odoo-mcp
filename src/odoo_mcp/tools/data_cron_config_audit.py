"""Which scheduled actions are badly configured?

Reads every `ir.cron` (archived ones too) and checks its configuration, not how it
runs: the user it runs as (`user_id`, an archived `res.users` is a dead account), the
model it acts on (`model_id`, which must still exist in `ir.model`), how often it runs
(`interval_number` with `interval_type`), and archived crons whose `nextcall` is
already in the past, which run at once if someone re-enables them.
"""

from datetime import UTC, datetime
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_datetime
from odoo_mcp.schemas.data_quality import DataQualityReport, Finding, Severity
from odoo_mcp.schemas.params import Positive
from odoo_mcp.tools._report import build_report, display, m2o_id, m2o_name

CHECK = "data_cron_config_audit"
MODEL = "ir.cron"
FIELDS = [
    "cron_name",
    "active",
    "user_id",
    "model_id",
    "interval_number",
    "interval_type",
    "nextcall",
]
ALL_RECORDS = {"context": {"active_test": False}}


async def _inactive_users(client: OdooClient, ids: set[int]) -> set[int]:
    if not ids:
        return set()
    rows: list[int] = await client.execute_kw(
        "res.users", "search", [[["id", "in", sorted(ids)], ["active", "=", False]]], ALL_RECORDS
    )
    return set(rows)


async def _existing_models(client: OdooClient, ids: set[int]) -> set[int]:
    if not ids:
        return set()
    rows: list[int] = await client.execute_kw("ir.model", "search", [[["id", "in", sorted(ids)]]])
    return set(rows)


async def data_cron_config_audit(
    client: OdooClient,
    min_interval_minutes: int = 5,
    min_severity: Severity = "info",
    limit: int = 100,
    now: datetime | None = None,
) -> DataQualityReport:
    now = now or datetime.now(UTC)
    crons: list[dict[str, Any]] = await client.execute_kw(
        MODEL, "search_read", [[]], {"fields": FIELDS, **ALL_RECORDS}
    )
    user_ids = {uid for c in crons if (uid := m2o_id(c["user_id"])) is not None}
    model_ids = {mid for c in crons if (mid := m2o_id(c["model_id"])) is not None}
    inactive_users = await _inactive_users(client, user_ids)
    existing_models = await _existing_models(client, model_ids)

    findings: list[Finding] = []
    for cron in crons:
        record = {
            "model": MODEL,
            "record_id": cron["id"],
            "record_name": display(cron["cron_name"], f"Cron {cron['id']}"),
            "age_days": None,
        }
        status = "active" if cron["active"] else "archived"
        if m2o_id(cron["user_id"]) in inactive_users:
            findings.append(
                Finding(
                    **record,
                    rule="inactive_user",
                    severity="critical" if cron["active"] else "warning",
                    detail=f"{status} cron runs as archived user {m2o_name(cron['user_id'])}",
                )
            )
        if m2o_id(cron["model_id"]) not in existing_models:
            findings.append(
                Finding(
                    **record,
                    rule="missing_model",
                    severity="critical",
                    detail=f"{status} cron points to a model that no longer exists",
                )
            )
        if (
            cron["active"]
            and cron["interval_type"] == "minutes"
            and cron["interval_number"] < min_interval_minutes
        ):
            findings.append(
                Finding(
                    **record,
                    rule="high_frequency",
                    severity="warning",
                    detail=f"runs every {cron['interval_number']} minute(s), "
                    f"more often than every {min_interval_minutes}",
                )
            )
        nextcall = parse_datetime(cron["nextcall"])
        if not cron["active"] and nextcall is not None and nextcall < now:
            findings.append(
                Finding(
                    **{**record, "age_days": (now - nextcall).days},
                    rule="archived_with_past_nextcall",
                    severity="info",
                    detail="archived, but its next run is already due: "
                    "re-enabling it runs it at once",
                )
            )

    return build_report(CHECK, len(crons), findings, min_severity, limit)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name=CHECK)
    async def data_cron_config_audit_tool(
        min_interval_minutes: Positive = 5,
        min_severity: Severity = "info",
        limit: Positive = 100,
    ) -> DataQualityReport:
        """Audit the configuration of every scheduled action (ir.cron), archived ones
        included. Findings: runs as an archived user (inactive_user), acts on a model
        that no longer exists (missing_model), active and scheduled more often than every
        `min_interval_minutes` minutes (high_frequency), archived with a next run already
        due, so re-enabling it fires it at once (archived_with_past_nextcall). It does not
        look at failures or delays. Findings are sorted by severity, then age."""
        return await data_cron_config_audit(get_client(), min_interval_minutes, min_severity, limit)
