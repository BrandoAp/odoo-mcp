"""Out-of-range arguments are rejected by the MCP layer before Odoo is called."""

from typing import Any, NoReturn

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from odoo_mcp.server import mcp
from odoo_mcp.tools import (
    data_contact_email_quality,
    data_crm_lead_integrity,
    data_cron_config_audit,
    data_order_invoice_mismatch,
    data_orphan_activities,
    data_stale_drafts,
    ops_module_inventory,
    ops_safety_check,
)

TOOL_MODULES = (
    data_contact_email_quality,
    data_cron_config_audit,
    data_crm_lead_integrity,
    data_order_invoice_mismatch,
    data_orphan_activities,
    data_stale_drafts,
    ops_module_inventory,
    ops_safety_check,
)

INVALID: list[tuple[str, dict[str, Any]]] = [
    ("ops_module_inventory", {"limit": 0}),
    ("data_cron_config_audit", {"min_interval_minutes": 0}),
    ("data_cron_config_audit", {"limit": -1}),
    ("data_contact_email_quality", {"min_bounces": 0}),
    ("data_contact_email_quality", {"limit": 0}),
    ("data_orphan_activities", {"limit": 0}),
    ("data_crm_lead_integrity", {"limit": -5}),
    ("data_order_invoice_mismatch", {"confirmed_within_days": 0}),
    ("data_order_invoice_mismatch", {"limit": 0}),
    ("data_stale_drafts", {"older_than_days": 0}),
    ("data_stale_drafts", {"limit": -1}),
]


def _no_odoo() -> NoReturn:
    raise AssertionError("an invalid argument reached Odoo")


@pytest.fixture(autouse=True)
def no_odoo(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in TOOL_MODULES:
        monkeypatch.setattr(module, "get_client", _no_odoo)


@pytest.mark.parametrize(("tool", "arguments"), INVALID)
async def test_out_of_range_arguments_are_rejected(tool: str, arguments: dict[str, Any]) -> None:
    async with Client(mcp) as client:
        with pytest.raises(ToolError, match="greater than or equal"):
            await client.call_tool(tool, arguments)


@pytest.mark.parametrize("tool", ["data_stale_drafts", "data_orphan_activities"])
async def test_unknown_severity_is_rejected(tool: str) -> None:
    async with Client(mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool(tool, {"min_severity": "urgent"})


async def test_bounds_and_severities_are_published_in_the_input_schema() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
    params = tools["data_stale_drafts"].input_schema["properties"]
    assert params["limit"]["minimum"] == 1
    assert params["older_than_days"]["minimum"] == 1
    assert params["min_severity"]["enum"] == ["info", "warning", "critical"]
