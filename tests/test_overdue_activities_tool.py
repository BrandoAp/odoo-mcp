from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import overdue_activities as tool

NOW = datetime(2026, 11, 19, 14, 0, 0, tzinfo=UTC)


def activity(id: int, deadline: str, user: Any, model: str = "crm.lead") -> dict[str, Any]:
    names = {"crm.lead": "Lead/Opportunity", "sale.order": "Sales Order"}
    return {
        "id": id,
        "res_model": model,
        "res_model_id": [1, names[model]],
        "res_name": f"Record {id}",
        "res_id": id * 10,
        "summary": False,
        "activity_type_id": [4, "To-Do"],
        "user_id": user,
        "date_deadline": deadline,
    }


JANE = [10, "Jane Smith"]
ADMIN = [2, "Administrator"]
ROWS = [
    activity(1, "2026-09-22", JANE, "sale.order"),
    activity(2, "2026-11-10", JANE),
    activity(3, "2026-11-18", False),
    activity(4, "2026-11-01", ADMIN),
]
SYSTEM = [{"id": 1, "res_id": 1}, {"id": 2, "res_id": 2}]


@pytest.fixture
def activities(odoo_results: dict[tuple[str, str], Any]) -> list[Any]:
    calls: list[Any] = []

    def respond(params: dict[str, Any]) -> httpx.Response:
        model, method, args, kwargs = params["args"][3:7]
        result: Any = {
            "search_count": 250,
            "search_read": SYSTEM if model == "ir.model.data" else ROWS,
        }[method]
        if model == "mail.activity" and method == "search_read":
            calls.append([*args, kwargs])
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": result})

    odoo_results[("object", "execute_kw")] = respond
    return calls


async def test_groups_overdue_activities(client: OdooClient, activities: list[Any]) -> None:
    report = await tool.overdue_activities(client, now=NOW)

    assert (report.open_activities, report.overdue_count, report.unassigned) == (250, 4, 1)
    assert (report.system_overdue, report.excluded_system) == (1, False)
    assert [(g.name, g.count, g.oldest_days) for g in report.by_user] == [
        ("Jane Smith", 2, 58),
        ("Administrator", 1, 18),
        ("Unassigned", 1, 1),
    ]
    assert [(a.id, a.system_user) for a in report.activities] == [
        (1, False),
        (2, False),
        (3, False),
        (4, True),
    ]
    assert report.by_record_type[0].name == "Lead/Opportunity"
    assert report.activities[0].record_type == "Sales Order"
    assert report.activities[0].summary is None
    assert ["date_deadline", "<", "2026-11-19"] in activities[-1][0]


async def test_filters_by_days_and_user(client: OdooClient, activities: list[Any]) -> None:
    await tool.overdue_activities(client, min_days=30, user="Jane", limit=1, now=NOW)
    domain = activities[-1][0]
    assert ["date_deadline", "<", "2026-10-21"] in domain
    assert ["user_id.name", "ilike", "Jane"] in domain


async def test_excludes_system_users(client: OdooClient, activities: list[Any]) -> None:
    report = await tool.overdue_activities(client, exclude_system=True, now=NOW)
    assert (report.overdue_count, report.system_overdue, report.excluded_system) == (3, 1, True)
    assert "Administrator" not in [g.name for g in report.by_user]


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, activities: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tool, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("overdue_activities")
    assert result.structured_content is not None
    assert result.structured_content["overdue_count"] == 4
