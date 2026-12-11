# Installation

## Requirements

- Python 3.11 or later and [uv](https://docs.astral.sh/uv/).
- Odoo 18 with the classic `/jsonrpc` API.
- `sale`, `crm` and `account` installed for the sales, CRM and accounting tools.

## Credentials

Create a dedicated Odoo user with read access to the models the tools use, then
generate an API key in **Preferences → Account Security → New API Key**. Copy
`.env.example` to `.env` and fill in:

```bash
ODOO_URL=https://your-instance.odoo.com
ODOO_DB=your_database
ODOO_USERNAME=user@example.com
ODOO_API_KEY=...
```

`.env` is gitignored. Real environment variables take precedence over it.

## With uv

```bash
uv sync
uv run odoo-mcp        # stdio
```

## Claude Code

The repo's `.mcp.json` registers the server. Open the project, approve it with `/mcp`
and ask "Check the connection to Odoo".

## Claude Desktop

Add the absolute path of `.venv/bin/odoo-mcp` under a top-level `mcpServers` key in
`claude_desktop_config.json` (**Settings → Developer → Edit Config**) and restart the
app completely. The README has the full steps.

## Docker Compose

```bash
docker compose up -d --build
```

The server listens on `http://127.0.0.1:8080/mcp`. It has no authentication yet, so
compose publishes the port only on `127.0.0.1`.
