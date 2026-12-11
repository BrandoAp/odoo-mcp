from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client
from odoo_mcp.schemas.connection import ConnectionStatus


async def check_connection(client: OdooClient) -> ConnectionStatus:
    version = await client.version()
    uid = await client.authenticate()
    [user] = await client.execute_kw(
        "res.users", "read", [[uid]], {"fields": ["name", "login", "company_id"]}
    )
    return ConnectionStatus(
        server_version=version["server_version"],
        database=client.database,
        uid=uid,
        user_name=user["name"],
        login=user["login"],
        # many2one fields come back as [id, name].
        company=user["company_id"][1] if user["company_id"] else "",
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="check_connection")
    async def check_connection_tool() -> ConnectionStatus:
        """Check the connection to Odoo: server version, database and authenticated user."""
        return await check_connection(get_client())
