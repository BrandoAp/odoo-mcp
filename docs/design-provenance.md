# Design provenance

odoo-mcp checks the operational health and data quality of an Odoo instance. Its tools
were designed from two sources only:

1. **Odoo's public documentation and source code** for version 18: how each standard
   model defines its fields, states and relations.
2. **The instance-health approach of this project:** every tool asks whether the
   configuration is safe or whether the data shows a broken process. None of them
   measures commercial performance.

The [FastMCP documentation](https://gofastmcp.com) was used for the server, its
parameter validation and its output schemas. No other code, documents or systems were
consulted.

## Sources per tool

| Tool | Public sources |
|---|---|
| `ops_safety_check` | [Security in Odoo](https://www.odoo.com/documentation/18.0/developer/reference/backend/security.html), [Data files and XML ids](https://www.odoo.com/documentation/18.0/developer/reference/backend/data.html), [External API](https://www.odoo.com/documentation/18.0/developer/reference/external_api.html), [base_groups.xml](https://github.com/odoo/odoo/blob/18.0/odoo/addons/base/security/base_groups.xml) |
| `ops_module_inventory` | [Module manifests](https://www.odoo.com/documentation/18.0/developer/reference/backend/module.html), [ir_module.py](https://github.com/odoo/odoo/blob/18.0/odoo/addons/base/models/ir_module.py) |
| `data_cron_config_audit` | [Scheduled actions](https://www.odoo.com/documentation/18.0/developer/reference/backend/actions.html#scheduled-actions-ir-cron), [ir_cron.py](https://github.com/odoo/odoo/blob/18.0/odoo/addons/base/models/ir_cron.py) |
| `data_contact_email_quality` | [Mixins and useful classes](https://www.odoo.com/documentation/18.0/developer/reference/backend/mixins.html), [mail_thread_blacklist.py](https://github.com/odoo/odoo/blob/18.0/addons/mail/models/mail_thread_blacklist.py) |
| `data_orphan_activities` | [Activities](https://www.odoo.com/documentation/18.0/applications/essentials/activities.html), [mail_activity.py](https://github.com/odoo/odoo/blob/18.0/addons/mail/models/mail_activity.py) |
| `data_crm_lead_integrity` | [CRM](https://www.odoo.com/documentation/18.0/applications/sales/crm.html), [crm_lead.py](https://github.com/odoo/odoo/blob/18.0/addons/crm/models/crm_lead.py), [sale_crm crm_lead.py](https://github.com/odoo/odoo/blob/18.0/addons/sale_crm/models/crm_lead.py) |
| `data_order_invoice_mismatch` | [Invoicing policy](https://www.odoo.com/documentation/18.0/applications/sales/sales/invoicing/invoicing_policy.html), [sale_order_line.py](https://github.com/odoo/odoo/blob/18.0/addons/sale/models/sale_order_line.py), [sale_order.py](https://github.com/odoo/odoo/blob/18.0/addons/sale/models/sale_order.py) |
| `data_stale_drafts` | [Payments](https://www.odoo.com/documentation/18.0/applications/finance/accounting/payments.html), [account_move.py](https://github.com/odoo/odoo/blob/18.0/addons/account/models/account_move.py), [account_payment.py](https://github.com/odoo/odoo/blob/18.0/addons/account/models/account_payment.py), [company.py](https://github.com/odoo/odoo/blob/18.0/addons/account/models/company.py) |

[Business rules](business-rules.md) explains how each tool uses these sources.
