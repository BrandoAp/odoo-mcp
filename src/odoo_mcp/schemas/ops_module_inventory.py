from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from odoo_mcp.schemas.data_quality import Severity

# odoo: author is Odoo S.A.; oca: Odoo Community Association; other: anyone else,
# including in-house modules.
Origin = Literal["odoo", "oca", "other"]
OriginFilter = Literal["any", "odoo", "oca", "other"]
InventoryRule = Literal["missing_author", "missing_version"]


class InstalledModule(BaseModel):
    name: str
    title: str
    author: str
    version: str
    license: str
    origin: Origin


class InventoryFinding(BaseModel):
    module: str
    rule: InventoryRule
    severity: Severity
    detail: str


class ModuleInventory(BaseModel):
    checked_at: datetime
    installed: int
    by_origin: dict[Origin, int]
    modules: list[InstalledModule]
    findings: list[InventoryFinding]
    truncated: bool
