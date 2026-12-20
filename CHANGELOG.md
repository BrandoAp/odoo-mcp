# Changelog

## Unreleased

### Fixed

- `data_crm_lead_integrity` and `data_orphan_activities` no longer use
  `crm.lead.won_status`, which was reported missing on Odoo 18. Won opportunities are
  those in a won stage (`stage_id.is_won`); lost ones are archived.

## 0.2.0

The project now focuses on the operational health and data quality of an Odoo
instance. Every tool was replaced: names, parameters and responses changed.

### Breaking changes

- Tools use two prefixes: `ops_*` for instance configuration and security, `data_*`
  for data quality.
- Every `data_*` tool returns a `DataQualityReport` (`check`, `scanned`, `findings`,
  `truncated`); each finding has a `rule`, a `severity` (`info`, `warning`,
  `critical`), a readable `detail` and `age_days`. They take `min_severity` and
  `limit`.
- Replaced tools, which now answer different questions:

  | 0.1 tool | 0.2 replacement |
  | --- | --- |
  | `check_connection` | `ops_safety_check` |
  | `module_update_status` | `ops_module_inventory` |
  | `list_cron_issues` | `data_cron_config_audit` |
  | `list_mail_failures` | `data_contact_email_quality` |
  | `overdue_activities` | `data_orphan_activities` |
  | `crm_pipeline_health` | `data_crm_lead_integrity` |
  | `list_uninvoiced_orders` | `data_order_invoice_mismatch` |
  | `draft_accounting_entries` | `data_stale_drafts` |

- Removed, because commercial analytics is out of scope: `crm_win_loss_analysis`,
  `sales_quotations_by_salesperson`.

### Added

- Read-only guarantee in code: `OdooClient.execute_kw` only accepts `search_read`,
  `read`, `search_count`, `read_group`, `fields_get` and `search`, and raises
  `ReadOnlyViolation` before any request for anything else.
  `tests/test_read_only_guard.py` checks it and runs every tool against a simulated
  Odoo.
- `docs/design-provenance.md`, listing the public sources behind each tool.

## 0.1.0

First release: ten monitoring tools for Odoo 18.
