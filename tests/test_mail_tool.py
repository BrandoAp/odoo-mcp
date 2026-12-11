import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
import respx
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import mail

NOW = datetime(2026, 11, 17, 14, 0, 0, tzinfo=UTC)

FAILED = {
    "id": 10,
    "create_date": "2026-11-16 09:30:00",
    "scheduled_date": False,
    "subject": "Order S00042",
    "email_from": "sales@example.com",
    "email_to": "customer@invalid",
    "failure_type": "mail_email_invalid",
    "failure_reason": "x" * 800,
    "model": "sale.order",
    "res_id": 42,
}
STUCK = {
    "id": 11,
    "create_date": "2026-11-17 12:00:00",
    "scheduled_date": False,
    "subject": False,
    "email_from": "noreply@example.com",
    "email_to": False,
    "failure_type": False,
    "failure_reason": False,
    "model": False,
    "res_id": 0,
}


@pytest.fixture
def mail_rows(odoo_results: dict[tuple[str, str], Any]) -> None:
    def respond(params: dict[str, Any]) -> httpx.Response:
        method, domain = params["args"][4], params["args"][5][0]
        rows = [FAILED] if ["state", "=", "exception"] in domain else [STUCK]
        result: Any = len(rows) if method == "search_count" else rows
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": result})

    odoo_results[("object", "execute_kw")] = respond


async def test_reports_failed_and_stuck_mails(client: OdooClient, mail_rows: None) -> None:
    report = await mail.list_mail_failures(client, now=NOW)

    assert (report.failed_count, report.stuck_count) == (1, 1)
    [failed] = report.failed
    assert failed.failure_type == "mail_email_invalid"
    assert failed.failure_reason is not None
    assert len(failed.failure_reason) == mail.MAX_REASON_LENGTH
    assert (failed.model, failed.res_id) == ("sale.order", 42)
    [stuck] = report.stuck
    # Odoo's empty values (False, 0) are normalized.
    assert (stuck.subject, stuck.email_to, stuck.model, stuck.res_id) == ("", "", None, None)


async def test_domains_use_odoo_utc_dates(
    client: OdooClient, mail_rows: None, mock_odoo: respx.Route
) -> None:
    await mail.list_mail_failures(client, lookback_hours=24, stuck_minutes=15, limit=5, now=NOW)
    calls = [json.loads(c.request.content)["params"]["args"] for c in mock_odoo.calls]
    mail_calls = [args for args in calls if args[3] == "mail.mail"]
    domains = [args[5][0] for args in mail_calls]
    assert ["create_date", ">=", "2026-11-16 14:00:00"] in domains[0]
    assert ["create_date", "<", "2026-11-17 13:45:00"] in domains[2]
    assert ["scheduled_date", "<=", "2026-11-17 14:00:00"] in domains[2]
    search_reads = [args for args in mail_calls if args[4] == "search_read"]
    assert all(args[6]["limit"] == 5 for args in search_reads)


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, mail_rows: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(mail, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("list_mail_failures")
    assert result.structured_content is not None
    assert result.structured_content["failed_count"] == 1
