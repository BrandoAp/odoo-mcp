from datetime import date, datetime

from pydantic import BaseModel


class WinLossGroup(BaseModel):
    name: str
    won: int
    lost: int
    open: int
    win_rate: float | None
    won_revenue: float
    median_days_to_win: float | None


class LostReason(BaseModel):
    reason: str
    count: int
    share: float


class LostWithoutReason(BaseModel):
    id: int
    name: str
    salesperson: str | None
    source: str | None
    closed_on: date | None


class WinLossReport(BaseModel):
    checked_at: datetime
    since: date | None
    won: int
    lost: int
    open: int
    win_rate: float | None
    won_revenue: float
    median_days_to_win: float | None
    by_salesperson: list[WinLossGroup]
    by_source: list[WinLossGroup]
    lost_reasons: list[LostReason]
    lost_without_reason_count: int
    lost_without_reason: list[LostWithoutReason]
