import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
import respx

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.settings import Settings

ODOO_URL = "https://odoo.test"

# Responses per (service, method) of a simulated Odoo 18.
DEFAULT_RESULTS: dict[tuple[str, str], Any] = {
    ("common", "version"): {"server_version": "18.0+e", "protocol_version": 1},
    ("common", "authenticate"): 7,
    ("object", "execute_kw"): [
        {"id": 7, "name": "Monitor Bot", "login": "bot@example.com", "company_id": [1, "Acme"]}
    ],
}


@pytest.fixture
def settings() -> Settings:
    # _env_file=None: tests must never read the real .env.
    return Settings(
        _env_file=None,
        odoo_url=ODOO_URL,
        odoo_db="test_db",
        odoo_username="bot@example.com",
        odoo_api_key="secret-key",
    )


@pytest.fixture
def odoo_results() -> dict[tuple[str, str], Any]:
    return dict(DEFAULT_RESULTS)


@pytest.fixture
def mock_odoo(odoo_results: dict[tuple[str, str], Any]) -> respx.Route:
    def handler(request: httpx.Request) -> httpx.Response:
        params = json.loads(request.content)["params"]
        result = odoo_results[(params["service"], params["method"])]
        if callable(result):
            return result(params)  # type: ignore[no-any-return]
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": None, "result": result})

    with respx.mock(base_url=ODOO_URL, assert_all_called=False) as router:
        yield router.post("/jsonrpc").mock(side_effect=handler)


@pytest.fixture
async def client(settings: Settings, mock_odoo: respx.Route) -> AsyncIterator[OdooClient]:
    odoo = OdooClient(settings)
    yield odoo
    await odoo.aclose()


def odoo_error(message: str) -> Callable[[dict[str, Any]], httpx.Response]:
    def respond(_params: dict[str, Any]) -> httpx.Response:
        error = {"code": 200, "message": "Odoo Server Error", "data": {"message": message}}
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": None, "error": error})

    return respond


def by_model(table: dict[tuple[str, str], Any]) -> Callable[[dict[str, Any]], httpx.Response]:
    """Answer execute_kw per (model, method). A value may be a callable that receives
    the call's args and kwargs, to answer per domain."""

    def respond(params: dict[str, Any]) -> httpx.Response:
        model, method, args, kwargs = params["args"][3:7]
        result = table[(model, method)]
        if callable(result):
            result = result(args, kwargs)
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": None, "result": result})

    return respond
