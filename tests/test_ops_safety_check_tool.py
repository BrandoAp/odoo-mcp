from datetime import UTC, datetime
from typing import Any

import pytest
import respx
from fastmcp import Client

from odoo_mcp.clients.odoo import OdooClient
from odoo_mcp.server import mcp
from odoo_mcp.settings import Settings
from odoo_mcp.tools import ops_safety_check
from tests.conftest import by_model

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def xml_ids(model_ids: dict[str, dict[int, str]]) -> Any:
    def respond(args: list[Any], _kwargs: dict[str, Any]) -> list[dict[str, Any]]:
        (_, _, model), (_, _, ids) = args[0]
        return [
            {"id": n, "module": x.split(".")[0], "name": x.split(".")[1], "res_id": rid}
            for n, (rid, x) in enumerate(model_ids[model].items())
            if rid in ids
        ]

    return respond


def odoo(groups: dict[int, str], user_xml_id: str = "__export__.res_users_7") -> Any:
    return by_model(
        {
            ("res.users", "read"): [{"id": 7, "groups_id": list(groups)}],
            ("ir.model.data", "search_read"): xml_ids(
                {"res.users": {7: user_xml_id}, "res.groups": groups}
            ),
        }
    )


async def test_read_only_user_is_safe(
    client: OdooClient, odoo_results: dict[tuple[str, str], Any]
) -> None:
    odoo_results[("object", "execute_kw")] = odoo({1: "base.group_user"})
    report = await ops_safety_check.ops_safety_check(client, now=NOW)
    assert (report.authenticated, report.verdict, report.findings) == (True, "safe", [])
    assert report.login == "bot@example.com"


async def test_broad_groups_and_admin_are_flagged(
    client: OdooClient, odoo_results: dict[tuple[str, str], Any]
) -> None:
    odoo_results[("object", "execute_kw")] = odoo(
        {2: "base.group_system", 3: "sales_team.group_sale_manager"}, "base.user_admin"
    )
    report = await ops_safety_check.ops_safety_check(client, now=NOW)
    assert report.verdict == "unsafe"
    assert [(f.rule, f.severity) for f in report.findings] == [
        ("superuser_account", "critical"),
        ("broad_write_group", "critical"),
        ("broad_write_group", "warning"),
    ]
    assert "base.group_system" in report.findings[1].detail


async def test_failed_login_is_a_finding_not_an_error(
    client: OdooClient, odoo_results: dict[tuple[str, str], Any]
) -> None:
    odoo_results[("common", "authenticate")] = False
    report = await ops_safety_check.ops_safety_check(client, now=NOW)
    assert (report.authenticated, report.verdict) == (False, "unsafe")
    assert [f.rule for f in report.findings] == ["authentication_failed"]


async def test_plain_http_to_a_remote_host_is_flagged(settings: Settings) -> None:
    insecure = settings.model_copy(update={"odoo_url": "http://erp.example.com"})
    with respx.mock(base_url="http://erp.example.com") as router:
        router.post("/jsonrpc").respond(json={"jsonrpc": "2.0", "result": False})
        report = await ops_safety_check.ops_safety_check(OdooClient(insecure), now=NOW)
    assert {f.rule for f in report.findings} == {"insecure_transport", "authentication_failed"}


@pytest.mark.parametrize("url", ["http://localhost:8069", "http://odoo.localhost", "https://x.io"])
def test_local_or_https_urls_are_fine(url: str) -> None:
    assert ops_safety_check._transport_finding(url) is None


async def test_tool_is_exposed_over_mcp(
    client: OdooClient,
    odoo_results: dict[tuple[str, str], Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    odoo_results[("object", "execute_kw")] = odoo({1: "base.group_user"})
    monkeypatch.setattr(ops_safety_check, "get_client", lambda: client)
    async with Client(mcp) as mcp_client:
        result = await mcp_client.call_tool("ops_safety_check")
    assert result.structured_content is not None
    assert result.structured_content["verdict"] == "safe"
