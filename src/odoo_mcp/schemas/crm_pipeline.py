from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

PipelineProblem = Literal[
    "no_activity",
    "overdue_activity",
    "past_close_date",
    "stale",
    "zero_probability",
    "no_source",
]


class OpportunityIssue(BaseModel):
    id: int
    name: str
    customer: str | None
    salesperson: str | None
    stage: str | None
    expected_revenue: float
    probability: float
    problems: list[PipelineProblem]
    next_activity_date: date | None
    close_date: date | None
    last_update: datetime
    days_without_update: int
    source: str | None


class WonWithoutSale(BaseModel):
    id: int
    name: str
    customer: str | None
    salesperson: str | None
    expected_revenue: float
    closed_at: datetime | None
    order_states: list[str]


class SalespersonSummary(BaseModel):
    salesperson: str | None
    open_opportunities: int
    with_problems: int
    expected_revenue: float


class PipelineHealthReport(BaseModel):
    checked_at: datetime
    stale_days: int
    open_opportunities: int
    problem_counts: dict[PipelineProblem, int]
    by_salesperson: list[SalespersonSummary]
    issues_count: int
    issues: list[OpportunityIssue]
    won_without_sale: list[WonWithoutSale]
