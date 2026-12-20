"""The read-only promise is enforced in code: the client refuses every ORM method outside
ALLOWED_METHODS before it sends a request, and no registered tool calls anything else."""

import pytest
import respx

from odoo_mcp.clients.odoo import ALLOWED_METHODS, OdooClient, ReadOnlyViolation

WRITE_METHODS = ["create", "write", "unlink", "copy", "action_confirm", "message_post"]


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
