from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class CronIssue(BaseModel):
    id: int
    name: str
    problems: list[Literal["failing", "overdue"]]
    interval: str
    lastcall: datetime | None
    nextcall: datetime
    minutes_overdue: int
    failure_count: int
    first_failure_date: datetime | None


class CronReport(BaseModel):
    checked_at: datetime
    active_crons: int
    issues: list[CronIssue]
