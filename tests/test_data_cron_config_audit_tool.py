from datetime import UTC, datetime
from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import data_cron_config_audit
from tests.conftest import by_model

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def cron(id: int, **values: Any) -> dict[str, Any]:
    return {
        "id": id,
        "cron_name": f"Cron {id}",
        "active": True,
        "user_id": [1, "OdooBot"],
        "model_id": [10, "Contact"],
        "interval_number": 1,
        "interval_type": "days",
        "nextcall": "2026-12-02 03:00:00",
        **values,
    }


@pytest.fixture
def crons(odoo_results: dict[tuple[str, str], Any]) -> list[Any]:
    calls: list[Any] = []

    def crons_read(args: list[Any], kwargs: dict[str, Any]) -> list[dict[str, Any]]:
        calls.append(kwargs)
        return [
            cron(1),  # healthy
            cron(2, user_id=[5, "Jane Smith"]),  # archived user
            cron(3, model_id=[99, "Removed"]),  # model gone
            cron(4, interval_number=1, interval_type="minutes"),
            cron(5, active=False, nextcall="2026-11-21 09:00:00"),
            cron(6, active=False, user_id=[5, "Jane Smith"]),
        ]

    odoo_results[("object", "execute_kw")] = by_model(
        {
            ("ir.cron", "search_read"): crons_read,
            ("res.users", "search"): [5],
            ("ir.model", "search"): [10],
        }
    )
    return calls


async def test_flags_configuration_problems(client: OdooClient, crons: list[Any]) -> None:
    report = await data_cron_config_audit.data_cron_config_audit(client, now=NOW)
    assert report.check == "data_cron_config_audit"
    assert report.scanned == 6
    assert [(f.record_id, f.rule, f.severity) for f in report.findings] == [
        (2, "inactive_user", "critical"),
        (3, "missing_model", "critical"),
        (4, "high_frequency", "warning"),
        (6, "inactive_user", "warning"),
        (5, "archived_with_past_nextcall", "info"),
    ]
    assert report.findings[-1].age_days == 10
    # Archived crons are part of the audit.
    assert crons[0]["context"] == {"active_test": False}


async def test_min_severity_and_limit(client: OdooClient, crons: list[Any]) -> None:
    report = await data_cron_config_audit.data_cron_config_audit(
        client, min_severity="critical", limit=1, now=NOW
    )
    assert [f.record_id for f in report.findings] == [2]
    assert report.truncated is True


async def test_interval_threshold_is_configurable(client: OdooClient, crons: list[Any]) -> None:
    report = await data_cron_config_audit.data_cron_config_audit(
        client, min_interval_minutes=1, now=NOW
    )
    assert "high_frequency" not in {f.rule for f in report.findings}


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, crons: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data_cron_config_audit, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("data_cron_config_audit", {"min_severity": "warning"})
    assert result.structured_content is not None
    assert len(result.structured_content["findings"]) == 4
