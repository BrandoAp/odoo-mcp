from datetime import UTC, datetime
from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import data_orphan_activities
from tests.conftest import by_model

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def activity(id: int, res_model: str, res_id: int, user: int = 2) -> dict[str, Any]:
    return {
        "id": id,
        "res_model": res_model,
        "res_id": res_id,
        "res_name": f"{res_model} {res_id}",
        "user_id": [user, "Jane Smith" if user == 2 else "John Doe"],
        "activity_type_id": [4, "To-Do"],
        "create_date": "2026-11-21 09:00:00",
    }


# What each model's search returns for the conditions the tool asks about.
EXISTING = {"res.partner": {10, 11}, "sale.order": {20, 21}}
ARCHIVED = {"res.partner": {11}}
CLOSED = {"sale.order": {21}}


def search(model: str) -> Any:
    def respond(args: list[Any], kwargs: dict[str, Any]) -> list[int]:
        assert kwargs["context"] == {"active_test": False}
        domain = args[0]
        wanted = set(domain[0][2])
        if len(domain) == 1:
            return sorted(wanted & EXISTING[model])
        if domain[1] == ["active", "=", False]:
            return sorted(wanted & ARCHIVED.get(model, set()))
        return sorted(wanted & CLOSED.get(model, set()))

    return respond


@pytest.fixture
def activities(odoo_results: dict[tuple[str, str], Any]) -> None:
    odoo_results[("object", "execute_kw")] = by_model(
        {
            ("mail.activity", "search_read"): [
                activity(1, "res.partner", 10),  # fine
                activity(2, "res.partner", 11),  # archived contact
                activity(3, "res.partner", 12),  # deleted contact
                activity(4, "sale.order", 21),  # cancelled order
                activity(5, "sale.order", 20, user=9),  # archived assignee
                activity(6, "x_old.model", 1),  # uninstalled model
            ],
            ("ir.model", "search_read"): [{"model": "res.partner"}, {"model": "sale.order"}],
            ("ir.model.fields", "search_read"): [{"model": "res.partner"}],
            ("res.partner", "search"): search("res.partner"),
            ("sale.order", "search"): search("sale.order"),
            ("res.users", "search"): [9],
        }
    )


async def test_flags_activities_nobody_can_act_on(client: OdooClient, activities: None) -> None:
    report = await data_orphan_activities.data_orphan_activities(client, now=NOW)
    assert report.scanned == 6
    assert [(f.record_id, f.rule, f.severity) for f in report.findings] == [
        (3, "missing_record", "critical"),
        (6, "missing_record", "critical"),
        (2, "archived_record", "warning"),
        (5, "inactive_assignee", "warning"),
        (4, "closed_record", "info"),
    ]
    first = report.findings[0]
    assert (first.model, first.record_name, first.age_days) == (
        "mail.activity",
        "To-Do on res.partner 12",
        10,
    )
    assert first.detail == "the record was deleted (res.partner,12)"


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, activities: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data_orphan_activities, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("data_orphan_activities", {"min_severity": "critical"})
    assert result.structured_content is not None
    assert [f["record_id"] for f in result.structured_content["findings"]] == [3, 6]


def test_won_opportunities_are_detected_by_stage() -> None:
    condition, _ = data_orphan_activities.CLOSED["crm.lead"]
    assert condition == ["stage_id.is_won", "=", True]
