# odoo-mcp

A read-only [MCP](https://modelcontextprotocol.io) server, built with [FastMCP](https://gofastmcp.com), that lets Claude (or any MCP client) monitor an Odoo 18 instance: scheduled actions, outgoing email, module upgrades, overdue activities, the CRM pipeline, quotations, uninvoiced orders and draft accounting entries.

It talks to Odoo through the standard JSON-RPC API with an API key, uses only standard Odoo modules and never writes anything.

## Tools

| Tool                              | What it does                                                                                                 | Parameters (default)                                                |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------- |
| `check_connection`                | Server version, database and authenticated user.                                                             | —                                                                   |
| `list_cron_issues`                | Active scheduled actions that are failing or overdue.                                                        | `overdue_minutes` (30)                                              |
| `list_mail_failures`              | Outgoing emails that failed or are stuck in the queue.                                                       | `lookback_hours` (168), `stuck_minutes` (30), `limit` (20)          |
| `module_update_status`            | Modules whose deployed code differs from the version in the database, or left half installed.                | `include_odoo` (false), `name` (""), `limit` (100)                  |
| `overdue_activities`              | Overdue activities grouped by assignee, record type and activity type.                                       | `min_days` (1), `user` (""), `limit` (50), `exclude_system` (false) |
| `crm_pipeline_health`             | Open opportunities with problems, a summary per salesperson and won opportunities without a confirmed order. | `stale_days` (30), `limit` (50)                                     |
| `crm_win_loss_analysis`           | Win rate, revenue and time to win by salesperson and source, plus loss reasons.                              | `days` (all), `limit` (30)                                          |
| `sales_quotations_by_salesperson` | Quotations per salesperson by state, conversion rate and pending or expired quotations.                      | `salesperson` (all), `days` (all), `limit` (10)                     |
| `list_uninvoiced_orders`          | Confirmed sales orders with an amount still to invoice.                                                      | `min_days` (30), `limit` (30)                                       |
| `draft_accounting_entries`        | Payments and journal entries forgotten in draft, and activities left on processed payments.                  | `min_days` (7), `limit` (50)                                        |

Integer parameters are bounded: `overdue_minutes`, `stuck_minutes` and the `min_days` of `list_uninvoiced_orders` and `draft_accounting_entries` must be at least 0; every other one at least 1. Out-of-range values are rejected before Odoo is queried; [`docs/tools.md`](docs/tools.md) lists each bound.

Every tool returns structured JSON (pydantic models), so the client gets an output schema as well as the data. The full reference, generated from the code, is in [`docs/tools.md`](docs/tools.md).

### Example questions

- "Check the connection to Odoo."
- "Are any scheduled actions failing?"
- "Did any emails fail this week?"
- "Which custom modules need an upgrade?"
- "Which activities are overdue, without the system ones?"
- "How healthy is the CRM pipeline?"
- "What is our win rate over the last 90 days, and why do we lose deals?"
- "How many quotations does each salesperson have pending?"
- "Which confirmed orders haven't been invoiced after 30 days?"
- "Are there payments or journal entries stuck in draft?"

## Requirements

- Python 3.11 or later and [uv](https://docs.astral.sh/uv/).
- Odoo 18 (the classic `/jsonrpc` API) with `sale`, `crm` and `account` installed for the sales, CRM and accounting tools. The system tools only need `base` and `mail`.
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

The repo ships a `.mcp.json`, so Claude Code picks the server up when you open the project. Approve it with `/mcp` and ask "Check the connection to Odoo".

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
├── tools/             # one module per tool: logic + register(mcp)
└── schemas/           # pydantic response models, one module per tool; params.py holds the bounded parameter types
tests/                 # pytest + respx, one file per tool
docs/                  # MkDocs Material technical docs
main.py                # re-exports `mcp` for platforms that load a file
```

### Adding a tool

1. Explore the data read-only (`fields_get`, `read_group`, a small sample) to confirm fields and types.
2. Create `schemas/<name>.py`, `tools/<name>.py` (an async function that takes an `OdooClient` plus `register(mcp)`) and `tests/test_<name>_tool.py`.
3. Register it in `server.py`, add it to an area in `reference.py` and regenerate the reference.
4. Add a row to the table above and its rule to `docs/business-rules.md`.

The `.claude/` folder has a `new-odoo-tool` skill with templates that walks Claude Code through these steps, an `odoo-query` skill for read-only exploration, hooks that run ruff on every edit and block edits to `.env` and `uv.lock`, and a `docs-sync-reviewer` subagent.

## License

[MIT](LICENSE)
