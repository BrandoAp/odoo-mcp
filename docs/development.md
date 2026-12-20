# Development

## Commands

```bash
uv sync                                   # install everything into .venv/
uv run pytest                             # all tests
uv run ruff check . && uv run ruff format .
uv run mypy src                           # strict mode
uv run odoo-mcp                           # run over stdio
FASTMCP_TRANSPORT=http uv run odoo-mcp    # run over HTTP on :8000/mcp
uv run python -m odoo_mcp.reference       # regenerate docs/tools.md
uv run mkdocs serve                       # these docs on 127.0.0.1:8000
```

## Adding a tool

1. **Explore first.** Use `fields_get`, `read_group` and a small sample to confirm the
   fields, their types and how values are distributed.
2. **Pick the prefix.** `ops_<name>` for instance configuration and security,
   `data_<name>` for data quality. Commercial analytics is out of scope.
3. **Write the tool** in `src/odoo_mcp/tools/<name>.py`: an async function that takes an
   `OdooClient` and, when it uses the current time, an injectable `now`, plus `register(mcp)`. A `data_*` tool builds
   `Finding`s and returns `build_report(...)`; an `ops_*` tool gets its own models in
   `src/odoo_mcp/schemas/<name>.py`. Only call read methods: the client refuses the rest.
4. **Register it** in `server.py` and add it to an area in `reference.py`.
5. **Test it** in `tests/test_<name>_tool.py`, with the real format of every field and
   one test through `fastmcp.Client(mcp)`.
6. **Document it**: a row in the README table, its rule in
   [Business rules](business-rules.md) with the public Odoo source that justifies it,
   a row in [Design provenance](design-provenance.md), and
   `uv run python -m odoo_mcp.reference`.

## Claude Code automations

| Type | Name | What it does |
|---|---|---|
| Hook | `ruff_on_edit.py` | Formats and lints every `.py` Claude edits and shows it the errors ruff can't fix. |
| Hook | `protect_files.py` | Blocks edits to `.env` and `uv.lock`. |
| Skill | `/new-odoo-tool` | The process on this page, with templates. |
| Skill | `/odoo-query` | Read-only queries against Odoo; rejects writes, binary fields and reads without `fields`. |
| Subagent | `docs-sync-reviewer` | Checks that the docs match the registered tools. |

They live in `.claude/`. `.claude/settings.local.json` is personal and gitignored.

The hooks run as `uv run --no-project --quiet python <script>` so they work the same on
macOS, Linux and Windows: `python3` does not exist on a standard Windows install (it is a
Microsoft Store shortcut that exits with code 49), and Claude Code only blocks an edit
when a hook exits with 2, so any other failure would silently disable
`protect_files.py`. `--no-project` because the scripts only use the standard library and
must not sync the project's environment on every edit. `uv` has to be on the `PATH`;
`tests/test_hooks.py` checks both hooks and their commands.

## These docs

Written in Markdown in `docs/` and built with MkDocs Material. `uv run mkdocs build`
runs in strict mode and fails on broken links. `docs/tools.md` is generated: never edit
it by hand.
