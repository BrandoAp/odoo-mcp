from datetime import date, datetime

from pydantic import BaseModel


class StateTotal(BaseModel):
    count: int
    amount: float


class PendingQuotation(BaseModel):
    id: int
    name: str
    customer: str | None
    state: str
    amount_untaxed: float
    date_order: datetime | None
    validity_date: date | None
    expired: bool


class SalespersonQuotations(BaseModel):
    user_id: int | None
    salesperson: str
    total: int
    total_amount: float
    by_state: dict[str, StateTotal]
    conversion_rate: float | None
    created_by_self: int
    pending_count: int
    pending_amount: float
    expired_count: int
    by_month: dict[str, int]
    pending: list[PendingQuotation]


class QuotationsReport(BaseModel):
    checked_at: datetime
    since: date | None
    salesperson_filter: str | None
    quotations: int
    salespeople: list[SalespersonQuotations]
