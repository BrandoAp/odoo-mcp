import json
from datetime import date
from typing import Any

import httpx
import pytest
import respx

from odoo_mcp.clients.odoo import OdooClient, OdooError, parse_date
from tests.conftest import odoo_error


async def test_authenticate_caches_uid(client: OdooClient, mock_odoo: respx.Route) -> None:
    assert await client.authenticate() == 7
    assert await client.authenticate() == 7
    assert mock_odoo.call_count == 1


async def test_execute_kw_sends_credentials(client: OdooClient, mock_odoo: respx.Route) -> None:
    await client.execute_kw("res.users", "read", [[7]], {"fields": ["name"]})
    params = json.loads(mock_odoo.calls.last.request.content)["params"]
    assert params["args"] == [
        "test_db",
        7,
        "secret-key",
        "res.users",
        "read",
        [[7]],
        {"fields": ["name"]},
    ]


async def test_failed_authentication_raises(
    client: OdooClient, odoo_results: dict[tuple[str, str], Any]
) -> None:
    odoo_results[("common", "authenticate")] = False
    with pytest.raises(OdooError, match="Authentication failed"):
        await client.authenticate()


async def test_odoo_error_is_raised_with_its_message(
    client: OdooClient, odoo_results: dict[tuple[str, str], Any]
) -> None:
    odoo_results[("object", "execute_kw")] = odoo_error("Access Denied")
    with pytest.raises(OdooError, match="Access Denied"):
        await client.execute_kw("res.partner", "search_count", [[]])


async def test_network_errors_are_retried(
    client: OdooClient, odoo_results: dict[tuple[str, str], Any]
) -> None:
    attempts = 0

    def flaky(_params: dict[str, Any]) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.ConnectError("connection refused")
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": {"server_version": "18.0"}})

    odoo_results[("common", "version")] = flaky
    assert (await client.version())["server_version"] == "18.0"
    assert attempts == 3


def test_parse_date_handles_odoo_dates() -> None:
    assert parse_date("2026-11-17") == date(2026, 11, 17)
    assert parse_date(False) is None


async def test_url_is_exposed_without_trailing_slash(client: OdooClient) -> None:
    assert client.url == "https://odoo.test"
