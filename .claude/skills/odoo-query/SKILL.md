---
name: odoo-query
description: Read-only query against the project's real Odoo (fields_get, search_count, read_group, search_read) to explore models, confirm fields and types or answer a one-off question about the data. Use it instead of writing throwaway scripts with get_client().
---

# Read-only queries against Odoo

Use this skill's script, which reuses the project's client and the credentials in `.env`:

```bash
uv run python .claude/skills/odoo-query/scripts/query.py MODEL METHOD '[ARGS JSON]' '{KWARGS JSON}'
```

## Rules

- **Read-only.** The script only accepts `search`, `search_read`, `search_count`, `read`, `read_group` and `fields_get`. Any write to Odoo is a one-off action that needs the user's explicit approval and is never done with this script.
- **Always pass `fields`** to `search_read` and `read`. The script rejects binary fields (images, attachments). To know whether they are set, use a `["field", "!=", false]` domain with `search_count`.
- **Don't read personal data you don't need** (emails, phones, ID numbers). To know whether they are missing, count with `= false` domains.
- **`fields_get` first.** Check a field's type before interpreting it: `date` comes as `"YYYY-MM-DD"`, `datetime` as `"YYYY-MM-DD HH:MM:SS"` in UTC, and `False` means empty.
- **Aggregate in Odoo, not in Python.** To count or sum, use `read_group` with `{"lazy": false}` instead of fetching every row.
- **Mind `active_test`.** To include archived records, pass `{"context": {"active_test": false}}`.

## Examples

```bash
# Field types
uv run python .claude/skills/odoo-query/scripts/query.py sale.order fields_get '[["state","validity_date"]]' '{"attributes":["type","selection"]}'

# Count per state
uv run python .claude/skills/odoo-query/scripts/query.py sale.order read_group '[[],["state"],["state"]]' '{"lazy":false}'

# How many contacts have no email, without reading the emails
uv run python .claude/skills/odoo-query/scripts/query.py res.partner search_count '[[["email","=",false]]]'
```
