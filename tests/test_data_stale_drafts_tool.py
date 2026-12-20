from datetime import UTC, datetime
from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import data_stale_drafts
from tests.conftest import by_model

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def draft(id: int, date: str, created: str, company: int = 1, **values: Any) -> dict[str, Any]:
    return {
        "id": id,
        "name": "/",
        "date": date,  # date field
        "create_date": created,  # datetime field
        "company_id": [company, "Acme Corp"],
        **values,
    }


@pytest.fixture
def drafts(odoo_results: dict[tuple[str, str], Any]) -> list[Any]:
    domains: list[Any] = []

    def payments(args: list[Any], _kwargs: dict[str, Any]) -> list[dict[str, Any]]:
        domains.append(args[0])
        return [draft(1, "2026-11-01", "2026-11-01 10:00:00", move_id=[50, "/"], name="PAY/1")]

    odoo_results[("object", "execute_kw")] = by_model(
        {
            ("account.payment", "search_read"): payments,
            ("account.move", "search_read"): [
                draft(50, "2026-11-01", "2026-11-01 10:00:00", auto_post="no"),  # the payment's
                draft(51, "2026-09-15", "2026-09-20 10:00:00", auto_post="no"),  # before lock
                draft(52, "2027-01-31", "2026-10-01 10:00:00", auto_post="monthly"),  # scheduled
                draft(53, "2026-10-01", "2026-10-01 10:00:00", auto_post="at_date"),  # missed
                draft(54, "2026-11-10", "2026-11-10 10:00:00", company=2, auto_post="no"),
            ],
            ("res.company", "read"): [
                {"id": 1, "fiscalyear_lock_date": "2026-09-30", "hard_lock_date": False},
                {"id": 2, "fiscalyear_lock_date": False, "hard_lock_date": False},
            ],
            ("account.payment", "search_count"): 3,
            ("account.move", "search_count"): 9,
        }
    )
    return domains


async def test_flags_stale_drafts_and_drafts_before_the_lock_date(
    client: OdooClient, drafts: list[Any]
) -> None:
    report = await data_stale_drafts.data_stale_drafts(client, now=NOW)
    assert report.scanned == 12
    assert [(f.model, f.record_id, f.rule, f.severity, f.age_days) for f in report.findings] == [
        ("account.move", 51, "draft_before_lock_date", "critical", 71),
        ("account.move", 53, "stale_draft", "warning", 60),
        ("account.payment", 1, "stale_draft", "warning", 29),
        ("account.move", 54, "stale_draft", "warning", 20),
    ]
    assert report.findings[1].record_name == "Draft journal entry 53"
    assert report.findings[2].record_name == "PAY/1"


async def test_age_threshold_is_applied_in_the_domain(
    client: OdooClient, drafts: list[Any]
) -> None:
    await data_stale_drafts.data_stale_drafts(client, older_than_days=30, now=NOW)
    assert drafts[0] == [["state", "=", "draft"], ["create_date", "<", "2026-11-01 09:00:00"]]


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, drafts: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data_stale_drafts, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("data_stale_drafts", {"min_severity": "critical"})
    assert result.structured_content is not None
    assert [f["record_id"] for f in result.structured_content["findings"]] == [51]
