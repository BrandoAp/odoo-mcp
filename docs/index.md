# odoo-mcp

A read-only MCP server that lets Claude monitor an Odoo 18 instance through the standard
JSON-RPC API. It covers system health (scheduled actions, outgoing email, module
upgrades, overdue activities), the CRM pipeline, quotations, uninvoiced orders and draft
accounting entries.

## What's in these docs

- [Installation](installation.md): requirements, credentials and client setup.
- [Architecture](architecture.md): layers, conventions and tests.
- [Business rules](business-rules.md): where each number comes from and the data pitfalls.
- [Development](development.md): commands and how to add a tool.
- [Tool reference](tools.md): every tool's parameters and response, generated from the code.

## Principles

- **Read-only.** Tools only call read methods. Any write to Odoo is a one-off action, never a tool.
- **Standard modules only.** Every tool works on a plain Odoo 18 with `sale`, `crm` and `account`.
- **Structured output.** Each tool returns a pydantic model, so clients get a schema.
- **No personal or large fields.** Tools request only the fields they need.
