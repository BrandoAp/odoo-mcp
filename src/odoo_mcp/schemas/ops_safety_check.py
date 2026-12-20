from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from odoo_mcp.schemas.data_quality import Severity

SafetyRule = Literal[
    "authentication_failed",
    "superuser_account",
    "broad_write_group",
    "insecure_transport",
    "user_not_readable",
]


class SafetyFinding(BaseModel):
    rule: SafetyRule
    severity: Severity
    detail: str


class SafetyReport(BaseModel):
    checked_at: datetime
    odoo_url: str
    database: str
    login: str
    authenticated: bool
    verdict: Literal["safe", "review", "unsafe"]
    findings: list[SafetyFinding]
