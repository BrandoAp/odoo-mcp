# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Read-only MCP server (FastMCP) for monitoring an Odoo 18 instance through standard modules only.

## Commands

The project uses **uv**. Do not use pip or Poetry. Dependencies live in `pyproject.toml` and are pinned in `uv.lock`, which is committed. Change dependencies only with `uv add`, `uv add --dev` or `uv remove`, never by editing `uv.lock` by hand.

```bash
uv sync                                   # install everything into .venv/
uv run pytest                             # all tests
uv run pytest tests/test_server.py::test_server_name   # a single test
uv run ruff check . && uv run ruff format .
uv run mypy src                           # strict mode, pydantic plugin
uv run odoo-mcp                           # run the server over stdio
FASTMCP_TRANSPORT=http uv run odoo-mcp    # run over HTTP on :8000/mcp
docker compose up -d --build              # build and run on 127.0.0.1:8080/mcp (reads .env)
uv run python -m odoo_mcp.reference       # regenerate docs/tools.md
uv run mkdocs serve                       # technical docs (mkdocs build is strict)
```

## Architecture

- **`src/` layout.** The package `odoo_mcp` is only importable once installed (`uv sync` installs it in editable mode). The console script `odoo-mcp` → `odoo_mcp.server:main` is the entry point for MCP clients and Docker.
- **`main.py`** (repo root) re-exports `mcp` for platforms that load a file (entrypoint `main.py:mcp`). It puts `src/` on `sys.path` first. Keep it a thin re-export.
- **`server.py`** holds the single `FastMCP` instance, `mcp`. `main()` calls `mcp.run()`; the transport comes from the `FASTMCP_*` environment variables (stdio by default; the Docker image sets `http`, `0.0.0.0` and `8080`).
- **`settings.py`** loads `ODOO_URL`, `ODOO_DB`, `ODOO_USERNAME`, `ODOO_API_KEY` and `LOG_LEVEL` with pydantic-settings, from the `.env` next to `pyproject.toml` and from the cwd, because Claude Desktop starts the server from a directory we don't control. The secret is a `SecretStr`: call `.get_secret_value()` only where the request is made. `compose.yaml` publishes the port only on `127.0.0.1` because the server has no authentication; keep it that way.
- **Layering:** `tools/` → `clients/odoo.py` (JSON-RPC over `/jsonrpc` with httpx, tenacity retries on network errors only, `parse_datetime`/`format_datetime` for Odoo's naive-UTC datetimes, `parse_date` for `date` fields) → `settings`.
- **One tool per module.** `tools/<name>.py` holds the logic as a plain async function that takes an `OdooClient` (and an injectable `now`), plus `register(mcp)`, which wraps it with `@mcp.tool` and calls `get_client()`. Type the wrapper's integer parameters with `NonNegative` (≥ 0) when 0 is a meaningful "any age" threshold, otherwise `Positive` (≥ 1: limits, windows, thresholds where 0 makes no sense) from `schemas/params.py`, so FastMCP rejects out-of-range values before Odoo is called and the bounds appear in the input schema and in `docs/tools.md`. Register each module in `server.py` and add it to an area in `reference.py`. Its pydantic response models live in `schemas/<name>.py`.
- **Tools are read-only and use standard Odoo modules only** (`base`, `mail`, `crm`, `sale`, `account`). Before writing a tool, inspect the data read-only (`fields_get`, `read_group`, samples). Never request large or personal fields. Any write to Odoo is a one-off action that needs explicit user approval, never a tool.
- **Check each field's type with `fields_get` before parsing it.** Odoo returns `date` fields as `"YYYY-MM-DD"`, `datetime` fields as `"YYYY-MM-DD HH:MM:SS"`, and `False` for empty values of any type. Test fixtures must use the real format of each field.
- `module_update_status`: Odoo's labels are swapped. `installed_version` ("Latest Version") is the version in the deployed `__manifest__.py`, computed and not stored, so it cannot go in a domain; `latest_version` ("Installed Version") is the version stored at the last install or upgrade. `write_date` is not an upgrade date.
- `overdue_activities`: open activities are the rows of `mail.activity` (Odoo 18 archives them when done); overdue means `date_deadline` before today. Administrator and OdooBot are looked up by XML id (`base.user_admin`, `base.user_root`), counted in `system_overdue` and dropped with `exclude_system`.
- `crm_win_loss_analysis` reads opportunities with `active_test: False` (losing archives them) and uses the stored `won_status`; Odoo 18 only sets `date_closed` on won opportunities, so a lost one's closing date is `write_date`.
- `sales_quotations_by_salesperson` counts every `sale.order` as a quotation: salesperson is `user_id`, creator is `create_uid`, amounts are untaxed, conversion is confirmed over non-cancelled, and a draft or sent order is expired once `validity_date` has passed.
- `draft_accounting_entries`: draft `account.payment` and `account.move` older than `min_days` (by `create_date`) are `stale_draft`. Moves with `auto_post` other than `no` and a future `date` are scheduled and counted apart; with a past date they are `auto_post_overdue`. It also lists open `mail.activity` rows on payments no longer in draft.
- **Tests:** pytest-asyncio with `asyncio_mode = "auto"`. `tests/conftest.py` mocks `/jsonrpc` with `respx`: the `odoo_results` fixture maps `(service, method)` to a result, or to a callable that receives the JSON-RPC `params` and returns an `httpx.Response`. The `settings` fixture passes `_env_file=None`, so tests never read the real `.env`. Each tool test also calls the tool through `fastmcp.Client(mcp)`, monkeypatching the tool module's `get_client`. Test data is fictitious (Acme Corp, Jane Smith, example.com).

## Claude Code setup

- **Hooks** (`.claude/settings.json`, scripts in `.claude/hooks/`): `ruff_on_edit.py` runs `ruff format` and `ruff check --fix` on every edited `.py`; `protect_files.py` blocks edits to `.env` and `uv.lock`. They run as `uv run --no-project --quiet python …`, never `python3`: on Windows `python3` is a Microsoft Store stub that exits with 49, which Claude Code treats as a non-blocking error, so the protection would silently do nothing. `tests/test_hooks.py` checks both hooks and the commands. Still run ruff, mypy and pytest before committing.
- **Skills:** `new-odoo-tool` is the workflow for building a tool, with templates; `odoo-query` runs read-only queries against the real Odoo (`uv run python .claude/skills/odoo-query/scripts/query.py MODEL METHOD ARGS KWARGS`). Use it instead of ad-hoc scripts.
- **Subagent:** run `docs-sync-reviewer` before committing a change to tools or their parameters.
- **MCP:** `.mcp.json` registers `odoo-mcp` and `context7`. All `mcp__odoo-mcp__*` tools are allowed without prompting because they are read-only.

## Documentation

**`README.md`, this `CLAUDE.md` and `docs/` must stay current with every change, in the same commit.** `docs/tools.md` is generated by `odoo_mcp/reference.py`; never edit it by hand, and `tests/test_reference.py` fails when it is stale. Add each tool's rule to `docs/business-rules.md`. `uv run mkdocs build` must pass (strict mode).

## Constraints

- Python ≥ 3.11. Ruff targets py311 with line length 100. Mypy runs in `strict` mode.
