"""Generate docs/tools.md from the tools registered on the server.

    uv run python -m odoo_mcp.reference          # rewrite the file
    uv run python -m odoo_mcp.reference --check  # fail if it is stale

It reads each tool's description (the docstring), its parameters with their defaults
and its response schema (the pydantic models in `schemas/`), so the reference cannot
drift from the code. tests/test_reference.py checks that the file is current.
"""

import asyncio
import sys
from pathlib import Path
from typing import Any

from fastmcp import Client

from odoo_mcp.server import mcp

OUTPUT = Path(__file__).resolve().parents[2] / "docs" / "tools.md"
AREAS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "System",
        (
            "check_connection",
            "list_cron_issues",
            "list_mail_failures",
            "module_update_status",
            "overdue_activities",
        ),
    ),
    ("CRM", ("crm_pipeline_health", "crm_win_loss_analysis")),
    ("Sales", ("sales_quotations_by_salesperson", "list_uninvoiced_orders")),
    ("Accounting", ("draft_accounting_entries",)),
)
OTHER_AREA = "Other"
HEADER = """# Tool reference

!!! note "Generated file"
    This file is generated from the code with
    `uv run python -m odoo_mcp.reference`. Do not edit it by hand: change the
    tool's docstring or models and regenerate it.

Every tool is read-only. Dates and times are in UTC.
"""


def _type(schema: dict[str, Any], path: str, nested: list[tuple[str, dict[str, Any]]]) -> str:
    """Readable type of a JSON Schema fragment. Objects with fields are recorded in
    `nested` with their path (e.g. `issues[]`) to describe them separately."""
    if "enum" in schema:
        return " \\| ".join(f"`{v}`" for v in schema["enum"])
    if "anyOf" in schema:
        options = [s for s in schema["anyOf"] if s.get("type") != "null"]
        optional = len(options) < len(schema["anyOf"])
        shown = " or ".join(_type(s, path, nested) for s in options)
        return f"{shown} (optional)" if optional else shown
    kind = schema.get("type")
    if kind == "array":
        return f"list of {_type(schema.get('items', {}), f'{path}[]', nested)}"
    if kind == "object":
        if "properties" in schema:
            nested.append((path, schema))
            return f"object [`{path}`](#{_anchor(path)})"
        values = schema.get("additionalProperties")
        if isinstance(values, dict):
            keys = schema.get("propertyNames", {})
            key = _type(keys, path, nested) if keys else "string"
            return f"dict {key} → {_type(values, f'{path}{{}}', nested)}"
        return "object"
    if kind == "string" and schema.get("format") in ("date", "date-time"):
        return "date" if schema["format"] == "date" else "datetime"
    names = {"string": "string", "integer": "integer", "number": "number", "boolean": "boolean"}
    shown = names.get(str(kind), str(kind or "any"))
    bounds = [
        f"{op} {schema[key]}" for key, op in (("minimum", "≥"), ("maximum", "≤")) if key in schema
    ]
    return f"{shown} ({', '.join(bounds)})" if bounds else shown


def _anchor(path: str) -> str:
    return "".join(c for c in path.lower() if c.isalnum() or c in "-_") or "response"


def _object_tables(tool: str, schema: dict[str, Any]) -> list[str]:
    """Response table plus one table per nested object."""
    lines: list[str] = []
    queue: list[tuple[str, dict[str, Any]]] = [("", schema)]
    while queue:
        path, obj = queue.pop(0)
        nested: list[tuple[str, dict[str, Any]]] = []
        rows = ["| Field | Type |", "|---|---|"]
        for name, spec in obj.get("properties", {}).items():
            child = f"{path}.{name}" if path else f"{tool}.{name}"
            rows.append(f"| `{name}` | {_type(spec, child, nested)} |")
        if path:
            lines += [f'<a id="{_anchor(path)}"></a>', f"**`{path.split('.', 1)[1]}`**", ""]
        lines += [*rows, ""]
        queue += nested
    return lines


def _params_table(schema: dict[str, Any]) -> list[str]:
    properties = schema.get("properties", {})
    if not properties:
        return ["No parameters."]
    rows = ["| Parameter | Type | Default |", "|---|---|---|"]
    for name, spec in properties.items():
        default = spec.get("default")
        shown = "—" if default is None else f"`{default}`"
        rows.append(f"| `{name}` | {_type(spec, name, [])} | {shown} |")
    return rows


def _tool_section(tool: Any) -> list[str]:
    lines = [f"### `{tool.name}`", "", " ".join((tool.description or "").split()), ""]
    lines += ["**Parameters**", "", *_params_table(tool.input_schema), ""]
    lines += ["**Response**", "", *_object_tables(tool.name, tool.output_schema or {})]
    return lines


async def render() -> str:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
    known = {name for _, names in AREAS for name in names}
    areas = [*AREAS, (OTHER_AREA, tuple(sorted(set(tools) - known)))]
    lines = [HEADER]
    for area, names in areas:
        lines += [f"## {area}", ""]
        for name in names:
            lines += _tool_section(tools[name])
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    content = asyncio.run(render())
    if "--check" in sys.argv:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != content:
            sys.exit(f"{OUTPUT} is stale: uv run python -m odoo_mcp.reference")
        return
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
