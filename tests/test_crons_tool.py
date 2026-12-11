import json
from datetime import UTC, datetime
from typing import Any

import pytest
import respx
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import crons

NOW = datetime(2026, 11, 17, 14, 0, 0, tzinfo=UTC)


def cron(id: int, nextcall: str, failure_count: int = 0, **extra: Any) -> dict[str, Any]:
    return {
        "id": id,
        "cron_name": f"Cron {id}",
        "nextcall": nextcall,
        "lastcall": "2026-11-17 13:55:00",
        "interval_number": 5,
        "interval_type": "minutes",
        "failure_count": failure_count,
        "first_failure_date": False,
        **extra,
    }


@pytest.fixture
def cron_rows(odoo_results: dict[tuple[str, str], Any]) -> list[dict[str, Any]]:
    rows = [
        cron(1, "2026-11-17 14:03:00"),  # on time
        cron(2, "2026-11-17 13:45:00"),  # 15 min late: within the margin
        cron(3, "2026-11-17 12:00:00"),  # 120 min late
        cron(
            4,
            "2026-11-17 14:01:00",
            failure_count=3,
            first_failure_date="2026-11-17 13:50:00",
        ),
        cron(5, "2026-11-17 10:00:00", failure_count=1),  # failing and also late
    ]
    odoo_results[("object", "execute_kw")] = rows
    return rows


async def test_reports_failing_and_overdue_crons(
    client: OdooClient, cron_rows: list[dict[str, Any]]
) -> None:
    report = await crons.list_cron_issues(client, now=NOW)

    assert report.active_crons == 5
    assert [(i.id, i.problems, i.minutes_overdue) for i in report.issues] == [
        (4, ["failing"], 0),
        (5, ["failing", "overdue"], 240),
        (3, ["overdue"], 120),
    ]
    assert report.issues[0].first_failure_date == datetime(2026, 11, 17, 13, 50, tzinfo=UTC)
    assert report.issues[0].interval == "5 minutes"


async def test_overdue_threshold_is_configurable(
    client: OdooClient, cron_rows: list[dict[str, Any]]
) -> None:
    report = await crons.list_cron_issues(client, overdue_minutes=10, now=NOW)
    assert 2 in [i.id for i in report.issues]


async def test_only_active_crons_are_requested(
    client: OdooClient, cron_rows: list[dict[str, Any]], mock_odoo: respx.Route
) -> None:
    await crons.list_cron_issues(client, now=NOW)
    args = json.loads(mock_odoo.calls.last.request.content)["params"]["args"]
    assert args[3:6] == ["ir.cron", "search_read", [[["active", "=", True]]]]


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, cron_rows: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(crons, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("list_cron_issues", {"overdue_minutes": 30})
    assert result.structured_content is not None
    assert result.structured_content["active_crons"] == 5
