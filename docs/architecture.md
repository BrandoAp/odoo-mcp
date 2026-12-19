# Architecture

## Layers

```
tools/<name>.py  →  clients/odoo.py  →  settings.py
      ↓
schemas/<name>.py
```

- **`server.py`** holds the single `FastMCP` instance, `mcp`, and registers every tool
  module. `main()` calls `mcp.run()`; the transport comes from the `FASTMCP_*`
  environment variables (stdio by default).
- **`settings.py`** loads `ODOO_URL`, `ODOO_DB`, `ODOO_USERNAME`, `ODOO_API_KEY` and
  `LOG_LEVEL` with pydantic-settings, from `.env` next to `pyproject.toml` and from the
  working directory. The API key is a `SecretStr`.
- **`clients/odoo.py`** is an async JSON-RPC client over httpx. It authenticates once,
  retries network errors (never Odoo errors) with tenacity, and provides
  `parse_datetime`, `parse_date` and `format_datetime`.

## One tool per module

Each `tools/<name>.py` contains:

1. a plain async function that takes an `OdooClient` (and an injectable `now`) and
   returns a pydantic model, and
2. `register(mcp)`, which wraps it with `@mcp.tool` and calls `get_client()`.

The wrapper's integer parameters use the bounded types in `schemas/params.py`:
`NonNegative` (≥ 0) when 0 is a meaningful "any age" threshold (such as `min_days`
of `draft_accounting_entries`), otherwise `Positive` (≥ 1) for limits, windows and
thresholds where 0 makes no sense (such as `stale_days`). FastMCP validates each call against them, so a
negative `limit` is rejected with an error instead of silently cutting the result
(`rows[:-5]`), and `limit=0`, which Odoo reads as "no limit", never reaches it.

Its response models live in `schemas/<name>.py`. Keeping the logic outside the decorator
makes it easy to test without MCP.

## Dates and empty values

Odoo returns `date` fields as `"YYYY-MM-DD"`, `datetime` fields as
`"YYYY-MM-DD HH:MM:SS"` in naive UTC, and `False` for any empty value. Always check a
field's type with `fields_get` before parsing it.

## Tests

`tests/conftest.py` mocks `/jsonrpc` with respx. The `odoo_results` fixture maps
`(service, method)` to a result, or to a callable that receives the JSON-RPC `params`
and returns an `httpx.Response`, so a test can answer per model or domain. Each tool
also has a test that calls it through `fastmcp.Client(mcp)`.
