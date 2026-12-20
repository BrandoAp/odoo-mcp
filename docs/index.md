# odoo-mcp

A read-only MCP server that checks the operational health and data quality of an Odoo 18
instance through the standard JSON-RPC API. `ops_*` tools check the instance's
configuration and security (is this server set up safely, what is installed); `data_*`
tools find records and settings that are incomplete, inconsistent or forgotten in a way
that points to a broken process. Commercial analytics is out of scope.

## What's in these docs

- [Installation](installation.md): requirements, credentials and client setup.
- [Architecture](architecture.md): layers, conventions and tests.
- [Business rules](business-rules.md): where each number comes from and the data pitfalls.
- [Development](development.md): commands and how to add a tool.
- [Tool reference](tools.md): every tool's parameters and response, generated from the code.
- [Design provenance](design-provenance.md): the public sources behind each tool.

## Principles

- **Read-only, enforced.** The client refuses any ORM method outside an allow-list of read
  methods before sending a request, and a test runs every tool to prove it.
- **Findings, not metrics.** `data_*` tools return findings with a severity in a shared
  `DataQualityReport`.
- **Standard modules only.** Every tool works on a plain Odoo 18 (`base`, `mail`, `crm`, `sale`, `account`).
- **Structured output.** Each tool returns a pydantic model, so clients get a schema.
- **No personal or large fields.** Tools request only the fields they need.
