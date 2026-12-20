"""The common output of every `data_*` tool: a list of findings with a severity."""

from typing import Literal

from pydantic import BaseModel

Severity = Literal["info", "warning", "critical"]
SEVERITY_RANK: dict[Severity, int] = {"info": 0, "warning": 1, "critical": 2}


class Finding(BaseModel):
    model: str
    record_id: int
    record_name: str
    rule: str
    severity: Severity
    detail: str
    age_days: int | None


class DataQualityReport(BaseModel):
    check: str
    scanned: int
    findings: list[Finding]
    truncated: bool
