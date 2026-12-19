---
name: new-odoo-tool
description: Build a read-only MCP tool for Odoo in this project, from data exploration to commit. Use it when the user asks to build, implement or add a new tool to the MCP server.
---

# Build an MCP tool for Odoo

Follow these steps in order. Explain the plan to the user before writing code.

## 1. Understand the rule before writing code

- If the tool depends on a custom module, **read its code** first: what it computes, what each state means, which fields are mirrors or computed, and what happens in edge cases. The tool must reproduce the module's rule, not invent one.
- **Explore the real data** with the `odoo-query` skill: `fields_get` for types, `read_group` to see how values are distributed, and a small sample. Look for anything that makes an obvious rule misleading (historic values, manual fields that look like states, SQL views).
- Tell the user what you found and the rule you propose before going on.

## 2. Write the tool

Use the templates in `templates/` in this folder:

| New file | Template |
|---|---|
| `src/odoo_mcp/schemas/<name>.py` | `templates/schema.py` |
| `src/odoo_mcp/tools/<name>.py` | `templates/tool.py` |
| `tests/test_<name>_tool.py` | `templates/test.py` |

- Logic in an async function that takes an `OdooClient` and an injectable `now`; `register(mcp)` wraps it with `@mcp.tool` and `get_client()`. Type the wrapper's integer parameters with `Positive` or `NonNegative` from `odoo_mcp.schemas.params`.
- Read-only. Never request binary or personal fields you don't need; to know whether they are set, use `search`/`search_count` domains.
- `parse_date` for `date` fields and `parse_datetime` for `datetime` fields.
- Write the tool's docstring for the model that will call it, naming each problem in parentheses.
- Register it in `src/odoo_mcp/server.py` (import plus `register` call) and add it to an area in `src/odoo_mcp/reference.py`.

## 3. Check

1. Run it against the real Odoo with a throwaway script in the scratchpad and check that the numbers make sense.
2. Tests with the real format of every field, including one through `fastmcp.Client(mcp)`.
3. `uv run pytest -q`, `uv run ruff check .` and `uv run mypy src`. The ruff hook formats on edit, but check the whole project.

## 4. Document (in the same commit)

- **README.md**: one row in the tools table (name, what it does, parameters with defaults; no blank lines inside the table), plus an example question.
- **CLAUDE.md**: any rule or pitfall you discovered.
- **docs/**: regenerate the reference with `uv run python -m odoo_mcp.reference` (never edit `docs/tools.md` by hand) and add the tool's rule to `docs/business-rules.md`. Check with `uv run mkdocs build`.
- Run the `docs-sync-reviewer` subagent before committing.

## 5. Commit

- Only if the user asked. One commit per tool.
- Don't push until the user asks.
- Remind the user to reconnect the server in Claude Code (`/mcp` → `odoo-mcp` → Reconnect).
