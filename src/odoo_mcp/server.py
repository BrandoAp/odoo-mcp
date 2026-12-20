from fastmcp import FastMCP

from odoo_mcp.tools import (
    data_contact_email_quality,
    data_crm_lead_integrity,
    data_cron_config_audit,
    data_order_invoice_mismatch,
    data_orphan_activities,
    data_stale_drafts,
    ops_module_inventory,
    ops_safety_check,
)

mcp = FastMCP("odoo-mcp")
ops_safety_check.register(mcp)
ops_module_inventory.register(mcp)
data_cron_config_audit.register(mcp)
data_contact_email_quality.register(mcp)
data_orphan_activities.register(mcp)
data_crm_lead_integrity.register(mcp)
data_order_invoice_mismatch.register(mcp)
data_stale_drafts.register(mcp)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
