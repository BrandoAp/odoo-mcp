---
name: new-odoo-tool
description: Build a read-only MCP tool for Odoo in this project, from data exploration to commit. Use it when the user asks to build, implement or add a new tool to the MCP server.
---

# Build an MCP tool for Odoo

Follow these steps in order. Explain the plan to the user before writing code.

## 0. Check the scope and pick the prefix

The project checks the operational health and data quality of an Odoo instance.

- `ops_<name>`: the instance's configuration and security (who the server logs in as, what is installed). Own response models in `schemas/<name>.py`.
- `data_<name>`: records or settings that are incomplete, inconsistent or forgotten and point to a broken process. Always returns `DataQualityReport` (findings with `rule`, `severity`, `detail`, `age_days`) and takes `min_severity` and `limit`.
- Commercial analytics (sales performance, conversion rates, forecasts, daily summaries) is out of scope: say so and stop.
- Design only from Odoo's public documentation and source code and from this repository.

## 1. Understand the rule before writing code

- **Read the standard Odoo 18 source** of the models involved (public docs or github.com/odoo/odoo, branch 18.0): what each field computes, what each state means, which fields are stored, related or computed, and the edge cases. The rule must follow Odoo's own definition, never a custom module's.
- **Explore the real data** with the `odoo-query` skill: `fields_get` for types, `read_group` to see how values are distributed, and a small sample. Look for anything that makes an obvious rule misleading (historic values, manual fields that look like states, SQL views).
- Tell the user what you found and the rule you propose before going on.

## 2. Write the tool

Use the templates in `templates/` in this folder:

| New file | Template |
|---|---|
| `src/odoo_mcp/tools/<tool name>.py` | `templates/tool.py` (a `data_*` tool) |
| `src/odoo_mcp/schemas/<tool name>.py` | `templates/schema.py` (only for an `ops_*` tool) |
| `tests/test_<tool name>_tool.py` | `templates/test.py` |

- Logic in an async function that takes an `OdooClient` and, when it uses the current time, an injectable `now`; `register(mcp)` wraps it with `@mcp.tool` and `get_client()`. Type the wrapper's integer parameters with `Positive` or `NonNegative` from `odoo_mcp.schemas.params`.
- Read-only: only `search_read`, `read`, `search_count`, `read_group`, `fields_get` and `search`. The client raises `ReadOnlyViolation` for anything else, and `tests/test_read_only_guard.py` runs every tool against an Odoo that answers empty results, so the tool must handle them. Never request binary or personal fields you don't need; to know whether they are set, use `search`/`search_count` domains.
- `parse_date` for `date` fields and `parse_datetime` for `datetime` fields.
- Severities: `critical` for broken data or an unsafe setup, `warning` for a probably broken process, `info` for something worth knowing.
- Write the tool's docstring for the model that will call it, naming each rule in parentheses.
- Register it in `src/odoo_mcp/server.py` (import plus `register` call) and add it to an area in `src/odoo_mcp/reference.py`.

## 3. Check

1. Run it against the real Odoo with a throwaway script in the scratchpad and check that the numbers make sense.
2. Tests with the real format of every field, including one through `fastmcp.Client(mcp)`.
3. `uv run pytest -q`, `uv run ruff check .` and `uv run mypy src`. The ruff hook formats on edit, but check the whole project.

## 4. Document (in the same commit)

- **README.md**: one row in the tools table (name, what it does, parameters with defaults; no blank lines inside the table), plus an example question.
- **CLAUDE.md**: any rule or pitfall you discovered.
- **docs/**: regenerate the reference with `uv run python -m odoo_mcp.reference` (never edit `docs/tools.md` by hand), add the tool's models, fields, rules with severity and a link to the public Odoo documentation or source to `docs/business-rules.md`, and a row to `docs/design-provenance.md`. Check with `uv run mkdocs build`.
- **CHANGELOG.md**: an entry for the new tool.
- Run the `docs-sync-reviewer` subagent before committing.

## 5. Commit

- Only if the user asked. One commit per tool.
- Don't push until the user asks.
- Remind the user to reconnect the server in Claude Code (`/mcp` → `odoo-mcp` → Reconnect).
