# Template: src/odoo_mcp/schemas/<name>.py — ONLY for an ops_* tool.
# A data_* tool needs no schema module: it returns DataQualityReport from
# odoo_mcp.schemas.data_quality (see templates/tool.py).
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from odoo_mcp.schemas.data_quality import Severity

# The rules the tool can report.
ExampleRule = Literal["rule_a", "rule_b"]


class ExampleFinding(BaseModel):
    rule: ExampleRule
    severity: Severity
    detail: str


class ExampleOpsReport(BaseModel):
    checked_at: datetime
    findings: list[ExampleFinding]
