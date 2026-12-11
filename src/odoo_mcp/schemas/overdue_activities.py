from datetime import date, datetime

from pydantic import BaseModel


class OverdueActivity(BaseModel):
    id: int
    record_type: str
    model: str
    record: str | None
    res_id: int
    summary: str | None
    activity_type: str | None
    assigned_to: str | None
    system_user: bool
    deadline: date
    days_overdue: int


class ActivityGroup(BaseModel):
    name: str
    count: int
    oldest_days: int


class OverdueActivitiesReport(BaseModel):
    checked_at: datetime
    open_activities: int
    overdue_count: int
    unassigned: int
    system_overdue: int
    excluded_system: bool
    by_user: list[ActivityGroup]
    by_record_type: list[ActivityGroup]
    by_activity_type: list[ActivityGroup]
    activities: list[OverdueActivity]
