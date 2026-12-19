from odoo_mcp import reference


async def test_tool_reference_is_up_to_date() -> None:
    expected = await reference.render()
    assert reference.OUTPUT.read_text(encoding="utf-8") == expected, (
        "docs/tools.md is stale: run `uv run python -m odoo_mcp.reference`"
    )


async def test_reference_lists_every_tool() -> None:
    content = await reference.render()
    from odoo_mcp.server import mcp

    tools = await mcp.list_tools()
    assert all(f"### `{tool.name}`" in content for tool in tools)
