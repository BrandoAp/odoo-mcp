# Template: src/odoo_mcp/schemas/<name>.py
# Pydantic response models: they are the tool's output schema for MCP clients.
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

# A Literal with the problems the tool flags, most severe first.
ExampleProblem = Literal["problem_a", "problem_b"]


class ExampleIssue(BaseModel):
    id: int
    name: str
    problems: list[ExampleProblem]
    due_date: date | None  # Odoo `date` fields -> date | None (False = empty)


class ExampleReport(BaseModel):
    checked_at: datetime
    records: int
    problem_counts: dict[ExampleProblem, int]
    issues_count: int  # total before applying `limit`
    issues: list[ExampleIssue]
