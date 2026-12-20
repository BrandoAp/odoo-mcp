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
- **`clients/odoo.py`** is an async JSON-RPC client over httpx. `execute_kw` refuses any
  method outside `ALLOWED_METHODS` (`search_read`, `read`, `search_count`, `read_group`,
  `fields_get`, `search`) with `ReadOnlyViolation`, before authenticating or sending a
  request. It authenticates once,
  retries network errors (never Odoo errors) with tenacity, and provides
  `parse_datetime`, `parse_date` and `format_datetime`.

## One tool per module

Tools are named `ops_<name>` (instance configuration and security) or `data_<name>`
(data quality), and the module is named after the tool. Each `tools/<name>.py` contains:

1. a plain async function that takes an `OdooClient` (and an injectable `now` when it uses the current time) and
   returns a pydantic model, and
2. `register(mcp)`, which wraps it with `@mcp.tool` and calls `get_client()`.

The wrapper's integer parameters use the bounded types in `schemas/params.py`:
`NonNegative` (≥ 0) when 0 is a meaningful "any age" threshold, otherwise `Positive`
(≥ 1) for limits, windows and thresholds where 0 makes no sense (such as
`older_than_days`). Every current tool uses `Positive`. FastMCP validates each call against them, so a
negative `limit` is rejected with an error instead of silently cutting the result
(`rows[:-5]`), and `limit=0`, which Odoo reads as "no limit", never reaches it.

Keeping the logic outside the decorator makes it easy to test without MCP.

## Response models

- Every `data_*` tool returns `DataQualityReport` from `schemas/data_quality.py`: the
  `check` name, `scanned`, a list of `Finding` (`model`, `record_id`, `record_name`,
  `rule`, `severity`, `detail`, `age_days`) and `truncated`. The tool collects findings
  and passes them to `tools/_report.build_report`, which applies `min_severity`, sorts
  by severity then age, and cuts at `limit`. The wrapper types `min_severity` as
  `Severity`, so FastMCP publishes the allowed values.
- `ops_*` tools have their own models in `schemas/<name>.py`.

## Dates and empty values

Odoo returns `date` fields as `"YYYY-MM-DD"`, `datetime` fields as
`"YYYY-MM-DD HH:MM:SS"` in naive UTC, and `False` for any empty value. Always check a
field's type with `fields_get` before parsing it.

## Tests

`tests/conftest.py` mocks `/jsonrpc` with respx. The `odoo_results` fixture maps
`(service, method)` to a result, or to a callable that receives the JSON-RPC `params`
and returns an `httpx.Response`; `by_model` builds such a callable from a
`(model, method)` table so a test can answer per model or domain. Each tool also has a
test that calls it through `fastmcp.Client(mcp)`. `tests/test_read_only_guard.py`
checks the allow-list and runs every registered tool against an empty simulated Odoo,
asserting it only calls allowed methods, so a new tool must survive empty answers.
