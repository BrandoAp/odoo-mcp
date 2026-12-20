# Template: src/odoo_mcp/tools/data_<name>.py (the module is named after the tool)
"""The question the tool answers and why it points to a broken process.

Name the standard Odoo 18 model and fields it reads and what Odoo means by them, with
the public documentation or source that says so (it also goes in
docs/business-rules.md and docs/design-provenance.md).
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_date, parse_datetime
from odoo_mcp.schemas.data_quality import DataQualityReport, Finding, Severity
from odoo_mcp.schemas.params import Positive
from odoo_mcp.tools._report import build_report, display

CHECK = "data_example"  # the tool's name, also the report's `check`
MODEL = "some.model"
FIELDS = ["name", "due_date", "create_date"]  # never large or personal fields


async def data_example(
    client: OdooClient,
    older_than_days: int = 30,
    min_severity: Severity = "info",
    limit: int = 100,
    now: datetime | None = None,
) -> DataQualityReport:
    now = now or datetime.now(UTC)  # injectable `now` for tests
    # Only read methods: the client refuses anything outside ALLOWED_METHODS.
    rows: list[dict[str, Any]] = await client.execute_kw(
        MODEL, "search_read", [[]], {"fields": FIELDS}
    )

    findings: list[Finding] = []
    for row in rows:
        created = parse_datetime(row["create_date"])
        due = parse_date(row["due_date"])
        if due and due < (now - timedelta(days=older_than_days)).date():
            findings.append(
                Finding(
                    model=MODEL,
                    record_id=row["id"],
                    record_name=display(row["name"], f"Record {row['id']}"),
                    rule="rule_a",
                    severity="warning",
                    detail=f"due on {due.isoformat()} and still open",
                    age_days=(now - created).days if created else None,
                )
            )

    # Applies min_severity, sorts by severity then age, cuts at limit.
    return build_report(CHECK, len(rows), findings, min_severity, limit)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name=CHECK)
    async def data_example_tool(
        older_than_days: Positive = 30, min_severity: Severity = "info", limit: Positive = 100
    ) -> DataQualityReport:
        """Docstring for the model: the question it answers, each rule with its name in
        parentheses, what the parameters do, what age_days means and that findings are
        sorted by severity, then age."""
        return await data_example(get_client(), older_than_days, min_severity, limit)
