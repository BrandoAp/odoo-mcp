# odoo-mcp

A read-only [MCP](https://modelcontextprotocol.io) server, built with [FastMCP](https://gofastmcp.com), that checks the operational health and data quality of an Odoo 18 instance: whether the server itself is configured safely, what is installed, and which records and settings are incomplete, inconsistent or forgotten in a way that points to a broken process.

It talks to Odoo through the standard JSON-RPC API with an API key, uses only standard Odoo modules and never writes anything (see [Read-only guarantee](#read-only-guarantee)). Commercial analytics (sales performance, conversion rates, forecasts) is out of scope.

## Tools

Tools are grouped by prefix: `ops_*` look at the instance's configuration and security, `data_*` look for data quality problems.

| Tool | What it finds | Parameters (default) |
| --- | --- | --- |
| `ops_safety_check` | Whether this server is configured safely: API key works, the user is not an administrator and has no broad write groups, HTTPS. | — |
| `ops_module_inventory` | Installed modules by origin (Odoo, OCA, other) with author and version; third-party modules without author or version. | `origin` (other), `limit` (200) |
| `data_cron_config_audit` | Scheduled actions run by archived users, on missing models, too frequent, or archived with a past next run. | `min_interval_minutes` (5), `min_severity` (info), `limit` (100) |
| `data_contact_email_quality` | Contacts with bounced, unparseable or cross-company duplicate emails. | `min_bounces` (1), `min_severity` (info), `limit` (100) |
| `data_orphan_activities` | Activities on deleted, archived or closed records, or assigned to archived users. | `min_severity` (info), `limit` (100) |
| `data_crm_lead_integrity` | Open opportunities without salesperson, customer, activity or revenue, or past their closing date; won ones without an order. | `min_severity` (info), `limit` (100) |
| `data_order_invoice_mismatch` | Confirmed orders whose invoiced quantities contradict ordered and delivered ones or the order's invoice status. | `confirmed_within_days` (365), `min_severity` (info), `limit` (100) |
| `data_stale_drafts` | Payments and journal entries left in draft, critical when dated before the lock date. | `older_than_days` (14), `min_severity` (info), `limit` (100) |

Every `data_*` tool returns the same structure, a `DataQualityReport`: the `check` name, how many records were `scanned`, a list of `findings` (model, record id and name, `rule`, `severity` of `info`, `warning` or `critical`, a readable `detail` and `age_days`) sorted by severity then age, and `truncated` when `limit` cut the list. `min_severity` drops findings below that level. Integer parameters must be at least 1; out-of-range values are rejected before Odoo is queried. The full reference, generated from the code, is in [`docs/tools.md`](docs/tools.md), and each rule is explained in [`docs/business-rules.md`](docs/business-rules.md).

### Example questions

- "Is this Odoo MCP server configured safely?"
- "Which third-party modules are installed, and do any lack an author?"
- "Are any scheduled actions badly configured?"
- "Which contacts have bouncing or invalid email addresses?"
- "Are there activities left on deleted or cancelled records?"
- "Which open opportunities have missing data? Only warnings and above."
- "Do any confirmed orders have invoicing that doesn't add up?"
- "Which payments or journal entries have been in draft for more than a month?"

## Read-only guarantee

The server never writes to Odoo, and that is enforced in code rather than by convention:

- `clients/odoo.py` defines `ALLOWED_METHODS`: `search_read`, `read`, `search_count`, `read_group`, `fields_get` and `search`. `execute_kw` raises `ReadOnlyViolation` for any other method (`create`, `write`, `unlink`, `copy`, `action_*`, `message_post`...) **before** it authenticates or sends a request.
- `tests/test_read_only_guard.py` checks that known write methods are refused with no HTTP request at all, and runs every registered tool against a simulated Odoo, asserting that each one only calls allowed methods.

Use a dedicated Odoo user with read access anyway: `ops_safety_check` tells you if the configured user has more rights than it needs.

## Migration from 0.1

Version 0.2 replaces every tool. Names, parameters and responses changed, so update prompts and integrations that call them.

| 0.1 tool | 0.2 replacement |
| --- | --- |
| `check_connection` | `ops_safety_check` |
| `module_update_status` | `ops_module_inventory` |
| `list_cron_issues` | `data_cron_config_audit` |
| `list_mail_failures` | `data_contact_email_quality` |
| `overdue_activities` | `data_orphan_activities` |
| `crm_pipeline_health` | `data_crm_lead_integrity` |
| `list_uninvoiced_orders` | `data_order_invoice_mismatch` |
| `draft_accounting_entries` | `data_stale_drafts` |
| `crm_win_loss_analysis` | removed (commercial analytics) |
| `sales_quotations_by_salesperson` | removed (commercial analytics) |

The replacements answer different questions: they check configuration and data quality, not runtime failures or sales performance. [`CHANGELOG.md`](CHANGELOG.md) has the details.

## Requirements

- Python 3.11 or later and [uv](https://docs.astral.sh/uv/).
- Odoo 18 (the classic `/jsonrpc` API). `data_crm_lead_integrity`, `data_order_invoice_mismatch` and `data_stale_drafts` need `crm`, `sale` and `account`; the other tools only need `base` and `mail`.
- An Odoo user with read access to those models and an [API key](https://www.odoo.com/documentation/18.0/developer/reference/external_api.html#api-keys) (Preferences → Account Security → New API Key). A dedicated read-only user is best.

## Installation

```bash
git clone https://github.com/BrandoAp/odoo-mcp.git
cd odoo-mcp
uv sync
cp .env.example .env   # then fill in the values
```

## Configuration

| Variable        | Description                                                  |
| --------------- | ------------------------------------------------------------ |
| `ODOO_URL`      | Base URL of your Odoo, e.g. `https://your-instance.odoo.com` |
| `ODOO_DB`       | Database name                                                |
| `ODOO_USERNAME` | Login of the API user                                        |
| `ODOO_API_KEY`  | The user's API key                                           |
| `LOG_LEVEL`     | Optional, `INFO` by default                                  |

The server reads `.env` from the project folder even when the client starts it from another directory. Real environment variables take precedence.

## Using it with Claude

### Claude Code

The repo ships a `.mcp.json`, so Claude Code picks the server up when you open the project. Approve it with `/mcp` and ask "Is this Odoo MCP server configured safely?".

To use it from any folder:

```bash
claude mcp add odoo-mcp -- uv run --directory /absolute/path/to/odoo-mcp odoo-mcp
```

### Claude Desktop

1. Get the absolute path of the executable that `uv sync` created:

   ```bash
   echo "$(pwd)/.venv/bin/odoo-mcp"
   ```

2. Open **Settings → Developer → Edit Config** and add the server under a top-level `mcpServers` key (next to any existing keys, never inside them):

   ```json
   {
     "mcpServers": {
       "odoo-mcp": {
         "command": "/absolute/path/to/odoo-mcp/.venv/bin/odoo-mcp"
       }
     }
   }
   ```

   The path must be absolute because Claude Desktop doesn't load your shell's `PATH`. On Windows the executable is `.venv\Scripts\odoo-mcp.exe` and every backslash must be doubled in JSON.

3. Quit Claude Desktop completely (Cmd+Q on macOS, **Quit** from the tray on Windows) and open it again.

Claude Desktop doesn't reload the server when the code changes: restart it after pulling or adding tools. Logs are in `~/Library/Logs/Claude/mcp-server-odoo-mcp.log` (Windows: `%APPDATA%\Claude\logs\`).

> claude.ai on the web only reaches remote MCP servers. This server can run over HTTP (see [Docker](#docker)), but it has **no authentication yet**: don't expose it on the internet, because anyone with the URL could query your Odoo.

## Docker

```bash
cp .env.example .env   # fill in the credentials
docker compose up -d --build
```

The server listens on `http://127.0.0.1:8080/mcp`, only on this machine. Change the host port with `ODOO_MCP_PORT`. Without compose:

```bash
docker build -t odoo-mcp .
docker run --rm --env-file .env -p 127.0.0.1:8080:8080 odoo-mcp
```

## Development

```bash
uv run pytest                                  # tests (Odoo is mocked with respx)
uv run ruff check . && uv run ruff format .    # lint and format
uv run mypy src                                # strict type checking
uv run odoo-mcp                                # run over stdio
FASTMCP_TRANSPORT=http uv run odoo-mcp         # run over HTTP on :8000/mcp
uv run python -m odoo_mcp.reference            # regenerate docs/tools.md
uv run mkdocs serve                            # technical docs on 127.0.0.1:8000
```

### Project structure

```
src/odoo_mcp/
├── server.py          # the FastMCP instance; registers every tool
├── settings.py        # configuration from .env (pydantic-settings)
├── reference.py       # generates docs/tools.md from the registered tools
├── clients/odoo.py    # async JSON-RPC client with retries and date helpers
├── tools/             # one module per tool (ops_*.py, data_*.py): logic + register(mcp); _report.py holds shared helpers
└── schemas/           # pydantic models: data_quality.py (shared by data_* tools), one module per ops_* tool, params.py
tests/                 # pytest + respx, one file per tool
docs/                  # MkDocs Material technical docs
main.py                # re-exports `mcp` for platforms that load a file
```

### Adding a tool

1. Explore the data read-only (`fields_get`, `read_group`, a small sample) to confirm fields and types.
2. Name it `ops_<name>` (configuration and security) or `data_<name>` (data quality). Create `tools/<name>.py` (an async function that takes an `OdooClient` plus `register(mcp)`) and `tests/test_<name>_tool.py`. A `data_*` tool returns `DataQualityReport` through `tools/_report.build_report`; an `ops_*` tool gets its own `schemas/<name>.py`.
3. Register it in `server.py`, add it to an area in `reference.py` and regenerate the reference.
4. Add a row to the table above and its rule to `docs/business-rules.md`.

The `.claude/` folder has a `new-odoo-tool` skill with templates that walks Claude Code through these steps, an `odoo-query` skill for read-only exploration, hooks that run ruff on every edit and block edits to `.env` and `uv.lock`, and a `docs-sync-reviewer` subagent.

## License

[MIT](LICENSE)
