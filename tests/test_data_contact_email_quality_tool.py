from typing import Any

import pytest
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.tools import data_contact_email_quality
from tests.conftest import by_model


def partners(args: list[Any], _kwargs: dict[str, Any]) -> list[dict[str, Any]]:
    domain = args[0]
    if domain[0][0] == "message_bounce":
        return [{"id": 1, "display_name": "Acme Corp", "message_bounce": 4}]
    if domain[-1] == ["email_normalized", "=", False]:
        return [{"id": 2, "display_name": "Jane Smith"}]
    # Contacts that share an address.
    return [
        {"id": 3, "display_name": "Acme Corp", "email_normalized": "info@example.com",
         "commercial_partner_id": [3, "Acme Corp"]},
        {"id": 4, "display_name": "Acme Corp, John Doe", "email_normalized": "info@example.com",
         "commercial_partner_id": [3, "Acme Corp"]},
        {"id": 5, "display_name": "Globex", "email_normalized": "sales@example.com",
         "commercial_partner_id": [5, "Globex"]},
        {"id": 6, "display_name": "Initech", "email_normalized": "sales@example.com",
         "commercial_partner_id": [6, "Initech"]},
    ]  # fmt: skip


@pytest.fixture
def contacts(odoo_results: dict[tuple[str, str], Any]) -> None:
    odoo_results[("object", "execute_kw")] = by_model(
        {
            ("res.partner", "search_count"): 40,
            ("res.partner", "search_read"): partners,
            ("res.partner", "read_group"): [
                {"email_normalized": "info@example.com", "__count": 2},
                {"email_normalized": "sales@example.com", "__count": 2},
                {"email_normalized": "solo@example.com", "__count": 1},
            ],
        }
    )


async def test_flags_bounces_invalid_and_cross_company_duplicates(
    client: OdooClient, contacts: None
) -> None:
    report = await data_contact_email_quality.data_contact_email_quality(client)
    assert report.scanned == 40
    assert [(f.record_id, f.rule, f.severity) for f in report.findings] == [
        (1, "bounced_email", "warning"),
        (2, "invalid_email", "warning"),
        (5, "duplicate_email", "info"),
        (6, "duplicate_email", "info"),
    ]
    assert report.findings[2].detail == "same email as contact(s) [6] of another company"


async def test_email_addresses_are_never_returned(client: OdooClient, contacts: None) -> None:
    report = await data_contact_email_quality.data_contact_email_quality(client)
    assert "@" not in report.model_dump_json()


async def test_min_severity_drops_duplicates(client: OdooClient, contacts: None) -> None:
    report = await data_contact_email_quality.data_contact_email_quality(
        client, min_severity="warning"
    )
    assert {f.rule for f in report.findings} == {"bounced_email", "invalid_email"}


async def test_tool_is_exposed_over_mcp(
    client: OdooClient, contacts: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data_contact_email_quality, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("data_contact_email_quality", {"limit": 1})
    assert result.structured_content is not None
    assert result.structured_content["truncated"] is True
