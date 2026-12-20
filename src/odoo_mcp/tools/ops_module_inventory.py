"""What is installed on this instance?

Reads `ir.module.module` rows in state `installed` with their manifest metadata
(`author`, `license`) and `latest_version`, the version Odoo stored when the module was
installed or last upgraded. The origin comes from the declared author. It does not
compare code versions or look for pending upgrades.
"""

from datetime import UTC, datetime
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client
from odoo_mcp.schemas.ops_module_inventory import (
    InstalledModule,
    InventoryFinding,
    ModuleInventory,
    Origin,
    OriginFilter,
)
from odoo_mcp.schemas.params import Positive

FIELDS = ["name", "shortdesc", "author", "latest_version", "license"]
ORIGINS: tuple[Origin, ...] = ("odoo", "oca", "other")


def origin_of(author: str) -> Origin:
    if "Odoo S.A." in author:
        return "odoo"
    if "Odoo Community Association" in author or "OCA" in author.split(","):
        return "oca"
    return "other"


def _findings(module: InstalledModule) -> list[InventoryFinding]:
    if module.origin == "odoo":
        return []
    findings: list[InventoryFinding] = []
    if not module.author:
        findings.append(
            InventoryFinding(
                module=module.name,
                rule="missing_author",
                severity="warning",
                detail="no author in __manifest__.py: nobody is accountable for this code",
            )
        )
    if not module.version:
        findings.append(
            InventoryFinding(
                module=module.name,
                rule="missing_version",
                severity="info",
                detail="no version recorded: upgrades of this module cannot be tracked",
            )
        )
    return findings


async def ops_module_inventory(
    client: OdooClient,
    origin: OriginFilter = "other",
    limit: int = 200,
    now: datetime | None = None,
) -> ModuleInventory:
    now = now or datetime.now(UTC)
    rows: list[dict[str, Any]] = await client.execute_kw(
        "ir.module.module",
        "search_read",
        [[["state", "=", "installed"]]],
        {"fields": FIELDS, "order": "name"},
    )
    modules = []
    for row in rows:
        author = (row["author"] or "").strip()
        modules.append(
            InstalledModule(
                name=row["name"],
                title=row["shortdesc"] or row["name"],
                author=author,
                version=row["latest_version"] or "",
                license=row["license"] or "",
                origin=origin_of(author),
            )
        )
    shown = [m for m in modules if origin in ("any", m.origin)]
    return ModuleInventory(
        checked_at=now,
        installed=len(modules),
        by_origin={o: sum(m.origin == o for m in modules) for o in ORIGINS},
        modules=shown[:limit],
        findings=[f for m in modules for f in _findings(m)],
        truncated=len(shown) > limit,
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="ops_module_inventory")
    async def ops_module_inventory_tool(
        origin: OriginFilter = "other", limit: Positive = 200
    ) -> ModuleInventory:
        """Inventory of the installed modules, counted by origin (odoo when the author
        is Odoo S.A., oca for the Odoo Community Association, other for third-party or
        in-house code), with author, recorded version and license. `origin` chooses
        which modules are listed (any for all); counts and findings always cover every
        installed module. Findings flag non-Odoo modules without a declared author
        (missing_author) or version (missing_version)."""
        return await ops_module_inventory(get_client(), origin, limit)
