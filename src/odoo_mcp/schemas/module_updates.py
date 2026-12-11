from datetime import datetime
from typing import Literal

from pydantic import BaseModel

ModuleProblem = Literal["pending_operation", "code_missing", "pending_upgrade", "no_db_version"]


class ModuleStatus(BaseModel):
    name: str
    title: str | None
    author: str | None
    state: str
    code_version: str | None
    db_version: str | None
    up_to_date: bool
    problem: ModuleProblem | None
    last_change: datetime | None
    changed_by: str | None


class ModuleUpdatesReport(BaseModel):
    checked_at: datetime
    include_odoo: bool
    reviewed: int
    by_state: dict[str, int]
    problem_counts: dict[ModuleProblem, int]
    issues_count: int
    modules: list[ModuleStatus]
