"""Read-only query against the Odoo in .env, using the project's client.

Usage (from the project root):
    uv run python .claude/skills/odoo-query/scripts/query.py MODEL METHOD [ARGS] [KWARGS]

ARGS and KWARGS are JSON. Examples:
    ... query.py sale.order fields_get '[["state","validity_date"]]' '{"attributes":["type"]}'
    ... query.py sale.order search_count '[[["state","=","sale"]]]'
    ... query.py sale.order read_group '[[],["user_id"],["user_id"]]' '{"lazy":false}'
    ... query.py res.partner search_read '[[["id","=",8]]]' '{"fields":["name"],"limit":5}'

Only read methods are allowed, and binary fields (images, attachments) are rejected:
they are checked with fields_get before querying.
"""

import asyncio
import json
import sys
from typing import Any

from odoo_mcp.clients.odoo import get_client

READ_METHODS = {"search", "search_read", "search_count", "read", "read_group", "fields_get"}


async def main(model: str, method: str, args: list[Any], kwargs: dict[str, Any]) -> None:
    if method not in READ_METHODS:
        sys.exit(f"Method not allowed: {method}. Read-only: {sorted(READ_METHODS)}")
    client = get_client()
    try:
        fields = kwargs.get("fields")
        if method == "read" and len(args) > 1 and not fields:
            fields = args[1]
        if method in {"search_read", "read"} and not fields:
            sys.exit(
                "Pass `fields`: all fields are never requested (they can be large or personal)."
            )
        if fields:
            types = await client.execute_kw(model, "fields_get", [fields], {"attributes": ["type"]})
            binary = [name for name, meta in types.items() if meta["type"] == "binary"]
            if binary:
                sys.exit(f"Binary fields not allowed: {binary}. Use a != False domain.")
        result = await client.execute_kw(model, method, args, kwargs)
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
    finally:
        await client.aclose()


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    asyncio.run(
        main(
            sys.argv[1],
            sys.argv[2],
            json.loads(sys.argv[3]) if len(sys.argv) > 3 else [],
            json.loads(sys.argv[4]) if len(sys.argv) > 4 else {},
        )
    )
