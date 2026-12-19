# Template: src/odoo_mcp/tools/<name>.py
"""What the tool checks and which module the rule comes from.

Explain here the module rule you reproduce (the module's file and method) and any
misleading Odoo data you found while exploring the real data.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP
from odoo_mcp.schemas.example import ExampleIssue, ExampleProblem, ExampleReport

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_date
from odoo_mcp.schemas.params import Positive

MODEL = "some.model"
FIELDS = ["name", "due_date"]  # never large or personal fields (payloads, images)
PROBLEMS: tuple[ExampleProblem, ...] = ("problem_a", "problem_b")


async def example_tool(
    client: OdooClient, days: int = 30, limit: int = 50, now: datetime | None = None
) -> ExampleReport:
    now = now or datetime.now(UTC)  # injectable `now` for tests
    today = now.date()
    rows: list[dict[str, Any]] = await client.execute_kw(
        MODEL, "search_read", [[]], {"fields": FIELDS}
    )

    issues: list[ExampleIssue] = []
    for row in rows:
        due = parse_date(row["due_date"])
        problems: list[ExampleProblem] = []
        if due and due < today:
            problems.append("problem_a")
        if due and due < today - timedelta(days=days):
            problems.append("problem_b")
        if problems:
            issues.append(
                ExampleIssue(id=row["id"], name=row["name"], problems=problems, due_date=due)
            )

    issues.sort(key=lambda i: (-len(i.problems), i.name))
    return ExampleReport(
        checked_at=now,
        records=len(rows),
        problem_counts={p: sum(p in i.problems for i in issues) for p in PROBLEMS},
        issues_count=len(issues),
        issues=issues[:limit],
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="example_tool")
    async def example_tool_tool(days: Positive = 30, limit: Positive = 50) -> ExampleReport:
        """Docstring for the model: what it checks, what each problem means (with its
        name in parentheses), what the parameters do and in which order it returns
        results."""
        return await example_tool(get_client(), days, limit)
