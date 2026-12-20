"""Is this MCP server configured safely?

A read-only server should log in with a user that cannot change much. Odoo grants
rights through groups on `res.users.groups_id` (many2many to `res.groups`), and each
standard group has a stable XML id in `ir.model.data` (`base.group_system` for
Settings, `base.group_erp_manager` for Access Rights, and so on), so the check resolves
the user's groups to XML ids and compares them with a list of broad write groups.
The administrator and the superuser are found the same way (`base.user_admin`,
`base.user_root`).
"""

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, OdooError, get_client
from odoo_mcp.schemas.data_quality import SEVERITY_RANK, Severity
from odoo_mcp.schemas.ops_safety_check import SafetyFinding, SafetyReport

# Standard groups that give wide write access, by XML id, with what they allow.
BROAD_WRITE_GROUPS: dict[str, tuple[Severity, str]] = {
    "base.group_system": ("critical", "Settings: can change any configuration"),
    "base.group_erp_manager": ("critical", "Access Rights: can grant itself any right"),
    "account.group_account_manager": ("warning", "Accounting administrator"),
    "sales_team.group_sale_manager": ("warning", "Sales administrator"),
    "base.group_partner_manager": ("info", "Contact creation: can create and edit contacts"),
}
SUPERUSERS = ("user_admin", "user_root")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def _transport_finding(url: str) -> SafetyFinding | None:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme == "https" or host in LOCAL_HOSTS or host.endswith(".localhost"):
        return None
    return SafetyFinding(
        rule="insecure_transport",
        severity="warning",
        detail=f"ODOO_URL uses {parsed.scheme}://, so the API key travels unencrypted",
    )


async def _xml_ids(client: OdooClient, model: str, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows: list[dict[str, Any]] = await client.execute_kw(
        "ir.model.data",
        "search_read",
        [[["model", "=", model], ["res_id", "in", ids]]],
        {"fields": ["module", "name", "res_id"]},
    )
    return {row["res_id"]: f"{row['module']}.{row['name']}" for row in rows}


async def ops_safety_check(client: OdooClient, now: datetime | None = None) -> SafetyReport:
    now = now or datetime.now(UTC)
    findings: list[SafetyFinding] = []
    if (transport := _transport_finding(client.url)) is not None:
        findings.append(transport)

    authenticated = True
    try:
        uid = await client.authenticate()
    except OdooError as error:
        authenticated = False
        findings.append(
            SafetyFinding(rule="authentication_failed", severity="critical", detail=str(error))
        )

    if authenticated:
        findings += await _user_findings(client, uid)

    worst = max((SEVERITY_RANK[f.severity] for f in findings), default=-1)
    findings.sort(key=lambda f: -SEVERITY_RANK[f.severity])
    return SafetyReport(
        checked_at=now,
        odoo_url=client.url,
        database=client.database,
        login=client.username,
        authenticated=authenticated,
        verdict="unsafe" if worst == 2 else "review" if worst == 1 else "safe",
        findings=findings,
    )


async def _user_findings(client: OdooClient, uid: int) -> list[SafetyFinding]:
    findings: list[SafetyFinding] = []
    users: list[dict[str, Any]] = await client.execute_kw(
        "res.users", "read", [[uid]], {"fields": ["groups_id"]}
    )
    if not users:
        return [
            SafetyFinding(
                rule="user_not_readable",
                severity="warning",
                detail=f"user {uid} cannot read its own record, so its groups are unknown",
            )
        ]

    user_xml_id = (await _xml_ids(client, "res.users", [uid])).get(uid, "")
    if user_xml_id in {f"base.{name}" for name in SUPERUSERS}:
        findings.append(
            SafetyFinding(
                rule="superuser_account",
                severity="critical",
                detail=f"the server logs in as {user_xml_id}; use a dedicated read-only user",
            )
        )

    group_xml_ids = set(
        (await _xml_ids(client, "res.groups", users[0]["groups_id"] or [])).values()
    )
    for xml_id, (severity, meaning) in BROAD_WRITE_GROUPS.items():
        if xml_id in group_xml_ids:
            findings.append(
                SafetyFinding(
                    rule="broad_write_group",
                    severity=severity,
                    detail=f"the user belongs to {xml_id} ({meaning})",
                )
            )
    return findings


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="ops_safety_check")
    async def ops_safety_check_tool() -> SafetyReport:
        """Check whether this MCP server is configured safely: the API key logs in
        (authentication_failed otherwise), the user is not the administrator or the
        superuser (superuser_account), it does not belong to groups with broad write
        access such as Settings or Access Rights (broad_write_group), and ODOO_URL uses
        HTTPS (insecure_transport). The verdict is unsafe with any critical finding,
        review with any warning, safe otherwise."""
        return await ops_safety_check(get_client())
