"""Odoo modules waiting for an upgrade (base, ir.module.module).

Odoo stores two versions per module and their labels are swapped:
- `installed_version` (label "Latest Version"): the version in the `__manifest__.py` of
  the code deployed on the server. It is computed on read and not stored, so it cannot
  go in a domain; the tool reads the modules and compares in Python.
- `latest_version` (label "Installed Version"): the version stored in the database the
  last time the module was installed or upgraded from Apps.
If they differ, the new code is deployed but nobody clicked "Upgrade" (pending_upgrade).
Without a code version the module is no longer on the server (code_missing). Without a
database version none was ever stored (no_db_version; it happens with
`studio_customization`, which Studio generates). The states `to upgrade`, `to install`
and `to remove` are scheduled operations that never finished (pending_operation).
`write_date` changes with any write to the record (a rebuild can touch many modules at
once): it is the last modification, not the last upgrade.
"""

from collections import Counter
from datetime import UTC, datetime
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_datetime
from odoo_mcp.schemas.module_updates import (
    ModuleProblem,
    ModuleStatus,
    ModuleUpdatesReport,
)
from odoo_mcp.schemas.params import Positive

ODOO_AUTHOR = "Odoo S.A."
PENDING_STATES = ["installed", "to upgrade", "to install", "to remove"]
PROBLEMS: tuple[ModuleProblem, ...] = (
    "pending_operation",
    "code_missing",
    "pending_upgrade",
    "no_db_version",
)
FIELDS = [
    "name",
    "shortdesc",
    "author",
    "state",
    "installed_version",
    "latest_version",
    "write_date",
    "write_uid",
]


def _problem(row: dict[str, Any]) -> ModuleProblem | None:
    if row["state"] != "installed":
        return "pending_operation"
    if not row["installed_version"]:
        return "code_missing"
    if not row["latest_version"]:
        return "no_db_version"
    if row["installed_version"] != row["latest_version"]:
        return "pending_upgrade"
    return None


async def module_update_status(
    client: OdooClient,
    include_odoo: bool = False,
    name: str = "",
    limit: int = 100,
    now: datetime | None = None,
) -> ModuleUpdatesReport:
    now = now or datetime.now(UTC)
    domain: list[Any] = [["state", "in", PENDING_STATES]]
    if not include_odoo:
        domain.append(["author", "!=", ODOO_AUTHOR])
    if name:
        domain.append(["name", "ilike", name])
    rows: list[dict[str, Any]] = await client.execute_kw(
        "ir.module.module", "search_read", [domain], {"fields": FIELDS, "order": "name"}
    )

    modules = [
        ModuleStatus(
            name=row["name"],
            title=row["shortdesc"] or None,
            author=row["author"] or None,
            state=row["state"],
            code_version=row["installed_version"] or None,
            db_version=row["latest_version"] or None,
            up_to_date=(problem := _problem(row)) is None,
            problem=problem,
            last_change=parse_datetime(row["write_date"]),
            changed_by=row["write_uid"][1] if row["write_uid"] else None,
        )
        for row in rows
    ]
    order = {p: i for i, p in enumerate(PROBLEMS)}
    modules.sort(key=lambda m: (order[m.problem] if m.problem else len(PROBLEMS), m.name))
    return ModuleUpdatesReport(
        checked_at=now,
        include_odoo=include_odoo,
        reviewed=len(modules),
        by_state=dict(Counter(m.state for m in modules)),
        problem_counts={p: sum(m.problem == p for m in modules) for p in PROBLEMS},
        issues_count=sum(m.problem is not None for m in modules),
        modules=modules[:limit],
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="module_update_status")
    async def module_update_status_tool(
        include_odoo: bool = False, name: str = "", limit: Positive = 100
    ) -> ModuleUpdatesReport:
        """Tell whether Odoo's modules are up to date as the Apps screen sees them:
        compares the version of the code deployed on the server with the one stored in
        the database at the last upgrade. Flags modules whose new code is deployed but
        nobody clicked "Upgrade" (pending_upgrade), modules whose code is no longer on
        the server (code_missing), modules that never stored a version (no_db_version,
        normal for `studio_customization`) and modules left half installed, upgraded or
        uninstalled (pending_operation). For each module it gives both versions and the
        record's last change with who made it, which is not always an upgrade. By
        default it only reviews custom modules (author other than Odoo S.A.);
        `include_odoo` adds the standard ones. `name` filters by technical name. At most
        `limit` modules, those with problems first and then by name."""
        return await module_update_status(get_client(), include_odoo, name, limit)
