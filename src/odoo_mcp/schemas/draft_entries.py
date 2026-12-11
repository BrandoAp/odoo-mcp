from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

DraftProblem = Literal["auto_post_overdue", "stale_draft"]


class DraftEntry(BaseModel):
    kind: Literal["payment", "move"]
    id: int
    reference: str | None
    move_type: str
    journal: str
    partner: str | None
    amount: float
    date: date | None
    created_at: datetime | None
    created_by: str | None
    days_old: int
    problem: DraftProblem


class DraftGroup(BaseModel):
    move_type: str
    journal: str
    count: int
    amount: float


class StaleActivity(BaseModel):
    id: int
    summary: str | None
    payment: str
    payment_state: str
    assigned_to: str | None
    deadline: date | None


class DraftEntriesReport(BaseModel):
    checked_at: datetime
    min_days: int
    draft_payments: int
    draft_payments_amount: float
    draft_moves: int
    scheduled_count: int
    scheduled_amount: float
    problem_counts: dict[DraftProblem, int]
    by_type: list[DraftGroup]
    entries_count: int
    entries: list[DraftEntry]
    stale_payment_activities_count: int
    stale_payment_activities: list[StaleActivity]
