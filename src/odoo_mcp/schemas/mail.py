from datetime import datetime

from pydantic import BaseModel


class MailProblem(BaseModel):
    id: int
    created_at: datetime
    scheduled_date: datetime | None
    subject: str
    email_from: str
    email_to: str
    failure_type: str | None
    failure_reason: str | None
    model: str | None
    res_id: int | None


class MailReport(BaseModel):
    checked_at: datetime
    failed_count: int
    stuck_count: int
    failed: list[MailProblem]
    stuck: list[MailProblem]
