from fastmcp import FastMCP

from odoo_mcp.tools import (
    crm_pipeline,
    crm_win_loss,
    data_contact_email_quality,
    data_cron_config_audit,
    draft_entries,
    ops_module_inventory,
    ops_safety_check,
    overdue_activities,
    sales_quotations,
    uninvoiced_orders,
)

mcp = FastMCP("odoo-mcp")
ops_safety_check.register(mcp)
ops_module_inventory.register(mcp)
data_cron_config_audit.register(mcp)
data_contact_email_quality.register(mcp)
overdue_activities.register(mcp)
crm_pipeline.register(mcp)
crm_win_loss.register(mcp)
sales_quotations.register(mcp)
uninvoiced_orders.register(mcp)
draft_entries.register(mcp)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
