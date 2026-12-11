from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Category = Literal["never_invoiced", "partially_invoiced"]


class PendingLine(BaseModel):
    product: str | None
    description: str
    quantity: float
    amount_untaxed: float


class UninvoicedOrder(BaseModel):
    id: int
    name: str
    category: Category
    date_order: datetime
    days_open: int
    customer: str | None
    salesperson: str | None
    amount_untaxed: float
    amount_invoiced: float
    pending_amount_untaxed: float
    pending_lines: list[PendingLine]


class CategoryTotal(BaseModel):
    orders: int
    pending_amount_untaxed: float


class UninvoicedOrdersReport(BaseModel):
    checked_at: datetime
    min_days: int
    totals: dict[Category, CategoryTotal]
    orders_count: int
    orders: list[UninvoicedOrder]
