"""The read-only promise is enforced in code: the client refuses every ORM method outside
ALLOWED_METHODS before it sends a request, and no registered tool calls anything else."""

import importlib
import json
import pkgutil
from typing import Any

import httpx
import pytest
import respx
from fastmcp import Client

import odoo_mcp.tools
from odoo_mcp.clients.odoo import ALLOWED_METHODS, OdooClient, ReadOnlyViolation
from odoo_mcp.server import mcp

WRITE_METHODS = ["create", "write", "unlink", "copy", "action_confirm", "message_post"]

# An empty answer of the right shape for each allowed method, so every tool can run
# end to end against a simulated Odoo that has no data.
EMPTY_RESULTS: dict[str, Any] = {
    "search_read": [],
    "read": [],
    "search": [],
    "search_count": 0,
    "read_group": [],
    "fields_get": {},
}


def test_allow_list_is_exactly_the_read_methods() -> None:
    assert ALLOWED_METHODS == {
        "search_read",
        "read",
        "search_count",
        "read_group",
        "fields_get",
        "search",
    }


@pytest.mark.parametrize("method", WRITE_METHODS)
async def test_write_methods_are_refused_without_any_request(
    client: OdooClient, mock_odoo: respx.Route, method: str
) -> None:
    with pytest.raises(ReadOnlyViolation, match=method):
        await client.execute_kw("res.partner", method, [[1]], {})
    assert mock_odoo.call_count == 0


@pytest.fixture
def methods_called(odoo_results: dict[tuple[str, str], Any]) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    def respond(params: dict[str, Any]) -> httpx.Response:
        model, method = params["args"][3], params["args"][4]
        calls.append((model, method))
        return httpx.Response(200, json={"jsonrpc": "2.0", "result": EMPTY_RESULTS[method]})

    odoo_results[("object", "execute_kw")] = respond
    return calls


def _tool_modules() -> list[Any]:
    names = [m.name for m in pkgutil.iter_modules(odoo_mcp.tools.__path__)]
    return [importlib.import_module(f"odoo_mcp.tools.{n}") for n in names if not n.startswith("_")]


async def test_every_registered_tool_only_uses_allowed_methods(
    client: OdooClient,
    methods_called: list[tuple[str, str]],
    mock_odoo: respx.Route,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for module in _tool_modules():
        monkeypatch.setattr(module, "get_client", lambda: client)

    async with Client(mcp) as mcp_client:
        tools = await mcp_client.list_tools()
        assert tools
        for tool in tools:
            before = len(methods_called)
            result = await mcp_client.call_tool(tool.name, {})
            assert not result.is_error, tool.name
            assert len(methods_called) > before, f"{tool.name} made no ORM call"

    assert {method for _, method in methods_called} <= ALLOWED_METHODS
    # Only the object service may run ORM methods; common is login and version only.
    services = {json.loads(c.request.content)["params"]["service"] for c in mock_odoo.calls}
    assert services <= {"common", "object"}
