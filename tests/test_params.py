"""Out-of-range arguments are rejected by the MCP layer before Odoo is called."""

from typing import Any, NoReturn

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from odoo_mcp.server import mcp
from odoo_mcp.tools import (
    crm_pipeline,
    crm_win_loss,
    data_contact_email_quality,
    data_cron_config_audit,
    draft_entries,
    ops_module_inventory,
    overdue_activities,
    sales_quotations,
    uninvoiced_orders,
)

TOOL_MODULES = (
    crm_pipeline,
    data_contact_email_quality,
    data_cron_config_audit,
    ops_module_inventory,
    crm_win_loss,
    draft_entries,
    overdue_activities,
    sales_quotations,
    uninvoiced_orders,
)

INVALID: list[tuple[str, dict[str, Any]]] = [
    ("ops_module_inventory", {"limit": 0}),
    ("data_cron_config_audit", {"min_interval_minutes": 0}),
    ("data_cron_config_audit", {"limit": -1}),
    ("data_contact_email_quality", {"min_bounces": 0}),
    ("data_contact_email_quality", {"limit": 0}),
    ("overdue_activities", {"min_days": 0}),
    ("overdue_activities", {"limit": -5}),
    ("crm_pipeline_health", {"stale_days": 0}),
    ("crm_pipeline_health", {"limit": -1}),
    ("crm_win_loss_analysis", {"days": 0}),
    ("crm_win_loss_analysis", {"limit": 0}),
    ("sales_quotations_by_salesperson", {"days": -30}),
    ("sales_quotations_by_salesperson", {"limit": 0}),
    ("list_uninvoiced_orders", {"min_days": -1}),
    ("list_uninvoiced_orders", {"limit": 0}),
    ("draft_accounting_entries", {"min_days": -1}),
    ("draft_accounting_entries", {"limit": -1}),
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


async def test_bounds_are_published_in_the_input_schema() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
    params = tools["draft_accounting_entries"].input_schema["properties"]
    assert params["limit"]["minimum"] == 1
    assert params["min_days"]["minimum"] == 0
    days = tools["crm_win_loss_analysis"].input_schema["properties"]["days"]
    assert {"type": "integer", "minimum": 1} in days["anyOf"]
