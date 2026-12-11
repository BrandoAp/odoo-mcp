# Business rules

Each tool reproduces how Odoo itself treats the data. This page explains where each
number comes from and the pitfalls worth knowing.

## System

| Tool | Models | Rule |
|---|---|---|
| `check_connection` | `res.users` | Server version, database and authenticated user. |
| `list_cron_issues` | `ir.cron` | Active scheduled actions with `failure_count > 0` or a next run more than `overdue_minutes` in the past. |
| `list_mail_failures` | `mail.mail` | Emails in `exception` state within the lookback window, and `outgoing` emails still queued after `stuck_minutes`. |
| `module_update_status` | `ir.module.module` | Compares `installed_version` (the deployed code's version; Odoo labels it "Latest Version" and doesn't store it) with `latest_version` (the version stored at the last upgrade; labelled "Installed Version"). Different values mean nobody clicked "Upgrade" (`pending_upgrade`); no code version means the module is gone from the server (`code_missing`); `to upgrade`, `to install` and `to remove` are unfinished operations (`pending_operation`). By default only modules whose author isn't Odoo S.A. are reviewed. `write_date` is not an upgrade date. |
| `overdue_activities` | `mail.activity` | An activity is open while it exists (Odoo 18 archives it when done) and overdue once its `date_deadline` has passed. Administrator and OdooBot are looked up by XML id (`base.user_admin`, `base.user_root`); `system_overdue` counts them and `exclude_system` drops them. |

## CRM

- **`crm_pipeline_health`**: open opportunities with no activity, an overdue activity, a
  past expected closing date, no changes in `stale_days`, 0% probability or no source.
  Separately, won opportunities without any confirmed sales order.
- **`crm_win_loss_analysis`**: reads opportunities with `active_test: False`, because
  losing an opportunity archives it, and uses the stored `won_status`. Odoo 18 only sets
  `date_closed` on won opportunities, so a lost one's closing date is its `write_date`.

## Sales

- **`sales_quotations_by_salesperson`**: every `sale.order` counts as a quotation,
  because every order starts as one. The salesperson is `user_id`; the creator is
  `create_uid`. Amounts are untaxed. Conversion is confirmed over non-cancelled. A
  pending quotation is expired once its `validity_date` has passed.
- **`list_uninvoiced_orders`**: confirmed orders with `invoice_status = "to invoice"`
  older than `min_days`, split into never invoiced and partially invoiced, with the
  pending lines.

## Accounting

- **`draft_accounting_entries`**: a draft payment (`account.payment`) or entry
  (`account.move`) created more than `min_days` ago is stuck (`stale_draft`). Entries
  with automatic posting (`auto_post` other than `no`) and a future date are scheduled,
  such as deferred revenue: they are counted apart and are not a problem. If their date
  has passed and they are still draft, automatic posting didn't happen
  (`auto_post_overdue`). Separately, it lists open activities on payments no longer in
  draft, which Odoo sometimes leaves behind.
