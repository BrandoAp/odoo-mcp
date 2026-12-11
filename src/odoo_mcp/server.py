from fastmcp import FastMCP

from odoo_mcp.tools import (
    connection,
    crons,
    mail,
    module_updates,
    overdue_activities,
    crm_pipeline,
    crm_win_loss,
    sales_quotations,
    uninvoiced_orders,
)

mcp = FastMCP("odoo-mcp")
connection.register(mcp)
crons.register(mcp)
mail.register(mcp)
module_updates.register(mcp)
overdue_activities.register(mcp)
crm_pipeline.register(mcp)
crm_win_loss.register(mcp)
sales_quotations.register(mcp)
uninvoiced_orders.register(mcp)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
