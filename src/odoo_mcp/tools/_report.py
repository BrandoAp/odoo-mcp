"""Helpers shared by the `data_*` tools."""

from typing import Any

from odoo_mcp.schemas.data_quality import SEVERITY_RANK, DataQualityReport, Finding, Severity


def build_report(
    check: str, scanned: int, findings: list[Finding], min_severity: Severity, limit: int
) -> DataQualityReport:
    """Drop findings below `min_severity`, sort the most severe and oldest first, and
    keep at most `limit` of them."""
    kept = [f for f in findings if SEVERITY_RANK[f.severity] >= SEVERITY_RANK[min_severity]]
    kept.sort(
        key=lambda f: (-SEVERITY_RANK[f.severity], -(f.age_days or 0), f.model, f.record_id, f.rule)
    )
    return DataQualityReport(
        check=check, scanned=scanned, findings=kept[:limit], truncated=len(kept) > limit
    )


def m2o_id(value: Any) -> int | None:
    """Id of a many2one value, which Odoo returns as [id, name] or False."""
    return int(value[0]) if value else None


def m2o_name(value: Any) -> str:
    return str(value[1]) if value else ""


def display(value: Any, fallback: str) -> str:
    """A record's name, or a fallback when Odoo returns False."""
    return str(value) if value else fallback
