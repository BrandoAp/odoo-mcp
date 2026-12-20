"""Which contacts have problematic email addresses?

`res.partner` inherits `mail.thread.blacklist`, which adds two stored fields this check
relies on: `message_bounce`, the number of bounces Odoo received for the contact, and
`email_normalized`, which Odoo computes from `email` and leaves empty when it cannot
parse an address. Duplicates are compared on `email_normalized` and ignored when the
contacts share a `commercial_partner_id` (a company and its own people). Email
addresses are read only to compare them; they never appear in the findings.
"""

from collections import defaultdict
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client
from odoo_mcp.schemas.data_quality import DataQualityReport, Finding, Severity
from odoo_mcp.schemas.params import Positive
from odoo_mcp.tools._report import build_report, display, m2o_id

CHECK = "data_contact_email_quality"
MODEL = "res.partner"
HAS_EMAIL = [["email", "!=", False]]


def _finding(row: dict[str, Any], rule: str, severity: Severity, detail: str) -> Finding:
    return Finding(
        model=MODEL,
        record_id=row["id"],
        record_name=display(row["display_name"], f"Contact {row['id']}"),
        rule=rule,
        severity=severity,
        detail=detail,
        age_days=None,
    )


async def _bounced(client: OdooClient, min_bounces: int) -> list[Finding]:
    rows: list[dict[str, Any]] = await client.execute_kw(
        MODEL,
        "search_read",
        [[["message_bounce", ">=", min_bounces]]],
        {"fields": ["display_name", "message_bounce"]},
    )
    return [
        _finding(
            row,
            "bounced_email",
            "warning",
            f"{row['message_bounce']} emails to this contact bounced",
        )
        for row in rows
    ]


async def _invalid(client: OdooClient) -> list[Finding]:
    rows: list[dict[str, Any]] = await client.execute_kw(
        MODEL,
        "search_read",
        [[*HAS_EMAIL, ["email_normalized", "=", False]]],
        {"fields": ["display_name"]},
    )
    return [
        _finding(row, "invalid_email", "warning", "the email cannot be parsed as an address")
        for row in rows
    ]


async def _duplicates(client: OdooClient) -> list[Finding]:
    groups: list[dict[str, Any]] = await client.execute_kw(
        MODEL,
        "read_group",
        [[["email_normalized", "!=", False]], ["email_normalized"], ["email_normalized"]],
        {"lazy": False},
    )
    shared = [g["email_normalized"] for g in groups if g["__count"] > 1]
    if not shared:
        return []
    rows: list[dict[str, Any]] = await client.execute_kw(
        MODEL,
        "search_read",
        [[["email_normalized", "in", shared]]],
        {"fields": ["display_name", "email_normalized", "commercial_partner_id"]},
    )
    by_email: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_email[row["email_normalized"]].append(row)

    findings: list[Finding] = []
    for contacts in by_email.values():
        if len({m2o_id(c["commercial_partner_id"]) or c["id"] for c in contacts}) < 2:
            continue  # same company: a shared address is normal
        for contact in contacts:
            others = sorted(c["id"] for c in contacts if c["id"] != contact["id"])
            findings.append(
                _finding(
                    contact,
                    "duplicate_email",
                    "info",
                    f"same email as contact(s) {others} of another company",
                )
            )
    return findings


async def data_contact_email_quality(
    client: OdooClient,
    min_bounces: int = 1,
    min_severity: Severity = "info",
    limit: int = 100,
) -> DataQualityReport:
    scanned: int = await client.execute_kw(MODEL, "search_count", [HAS_EMAIL])
    findings = [
        *await _bounced(client, min_bounces),
        *await _invalid(client),
        *await _duplicates(client),
    ]
    return build_report(CHECK, scanned, findings, min_severity, limit)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name=CHECK)
    async def data_contact_email_quality_tool(
        min_bounces: Positive = 1, min_severity: Severity = "info", limit: Positive = 100
    ) -> DataQualityReport:
        """Find active contacts (res.partner) with problematic email addresses: at least
        `min_bounces` bounced emails (bounced_email), an email Odoo cannot parse
        (invalid_email), or the same email as a contact of another company
        (duplicate_email). `scanned` is the number of contacts with an email. Email
        addresses are never returned. It does not look at the outgoing mail queue."""
        return await data_contact_email_quality(get_client(), min_bounces, min_severity, limit)
