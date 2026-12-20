# Tool reference

!!! note "Generated file"
    This file is generated from the code with
    `uv run python -m odoo_mcp.reference`. Do not edit it by hand: change the
    tool's docstring or models and regenerate it.

Every tool is read-only. Dates and times are in UTC.

## Instance configuration

### `ops_safety_check`

Check whether this MCP server is configured safely: the API key logs in (authentication_failed otherwise), the user is not the administrator or the superuser (superuser_account), it does not belong to groups with broad write access such as Settings or Access Rights (broad_write_group), and ODOO_URL uses HTTPS (insecure_transport). The verdict is unsafe with any critical finding, review with any warning, safe otherwise.

**Parameters**

No parameters.

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `odoo_url` | string |
| `database` | string |
| `login` | string |
| `authenticated` | boolean |
| `verdict` | `safe` \| `review` \| `unsafe` |
| `findings` | list of object [`ops_safety_check.findings[]`](#ops_safety_checkfindings) |

<a id="ops_safety_checkfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `rule` | `authentication_failed` \| `superuser_account` \| `broad_write_group` \| `insecure_transport` \| `user_not_readable` |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |

### `ops_module_inventory`

Inventory of the installed modules, counted by origin (odoo when the author is Odoo S.A., oca for the Odoo Community Association, other for third-party or in-house code), with author, recorded version and license. `origin` chooses which modules are listed (any for all); counts and findings always cover every installed module. Findings flag non-Odoo modules without a declared author (missing_author) or version (missing_version).

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `origin` | `any` \| `odoo` \| `oca` \| `other` | `other` |
| `limit` | integer (≥ 1) | `200` |

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `installed` | integer |
| `by_origin` | dict `odoo` \| `oca` \| `other` → integer |
| `modules` | list of object [`ops_module_inventory.modules[]`](#ops_module_inventorymodules) |
| `findings` | list of object [`ops_module_inventory.findings[]`](#ops_module_inventoryfindings) |
| `truncated` | boolean |

<a id="ops_module_inventorymodules"></a>
**`modules[]`**

| Field | Type |
|---|---|
| `name` | string |
| `title` | string |
| `author` | string |
| `version` | string |
| `license` | string |
| `origin` | `odoo` \| `oca` \| `other` |

<a id="ops_module_inventoryfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `module` | string |
| `rule` | `missing_author` \| `missing_version` |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |

## System data

### `data_cron_config_audit`

Audit the configuration of every scheduled action (ir.cron), archived ones included. Findings: runs as an archived user (inactive_user), acts on a model that no longer exists (missing_model), active and scheduled more often than every `min_interval_minutes` minutes (high_frequency), archived with a next run already due, so re-enabling it fires it at once (archived_with_past_nextcall). It does not look at failures or delays. Findings are sorted by severity, then age.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `min_interval_minutes` | integer (≥ 1) | `5` |
| `min_severity` | `info` \| `warning` \| `critical` | `info` |
| `limit` | integer (≥ 1) | `100` |

**Response**

| Field | Type |
|---|---|
| `check` | string |
| `scanned` | integer |
| `findings` | list of object [`data_cron_config_audit.findings[]`](#data_cron_config_auditfindings) |
| `truncated` | boolean |

<a id="data_cron_config_auditfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `model` | string |
| `record_id` | integer |
| `record_name` | string |
| `rule` | string |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |
| `age_days` | integer (optional) |

### `data_contact_email_quality`

Find active contacts (res.partner) with problematic email addresses: at least `min_bounces` bounced emails (bounced_email), an email Odoo cannot parse (invalid_email), or the same email as a contact of another company (duplicate_email). `scanned` is the number of contacts with an email. Email addresses are never returned. It does not look at the outgoing mail queue.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `min_bounces` | integer (≥ 1) | `1` |
| `min_severity` | `info` \| `warning` \| `critical` | `info` |
| `limit` | integer (≥ 1) | `100` |

**Response**

| Field | Type |
|---|---|
| `check` | string |
| `scanned` | integer |
| `findings` | list of object [`data_contact_email_quality.findings[]`](#data_contact_email_qualityfindings) |
| `truncated` | boolean |

<a id="data_contact_email_qualityfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `model` | string |
| `record_id` | integer |
| `record_name` | string |
| `rule` | string |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |
| `age_days` | integer (optional) |

### `data_orphan_activities`

Find open activities (mail.activity) that nobody can act on: the record they belong to was deleted or its model uninstalled (missing_record), is archived (archived_record) or is closed, such as a cancelled order, entry or payment or a won opportunity (closed_record); or they are assigned to an archived user (inactive_assignee). age_days is the activity's age. Findings are sorted by severity, then age.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `min_severity` | `info` \| `warning` \| `critical` | `info` |
| `limit` | integer (≥ 1) | `100` |

**Response**

| Field | Type |
|---|---|
| `check` | string |
| `scanned` | integer |
| `findings` | list of object [`data_orphan_activities.findings[]`](#data_orphan_activitiesfindings) |
| `truncated` | boolean |

<a id="data_orphan_activitiesfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `model` | string |
| `record_id` | integer |
| `record_name` | string |
| `rule` | string |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |
| `age_days` | integer (optional) |

## Business data

### `data_crm_lead_integrity`

Find opportunities (crm.lead) with incomplete or inconsistent data. Open opportunities: no salesperson (no_salesperson), no customer (no_customer), no planned activity (no_next_activity), an expected closing date in the past (past_expected_close, age_days counts the days since), zero expected revenue (zero_expected_revenue). With sale_crm installed, won opportunities still active without any sales order (won_without_order). Findings are sorted by severity, then age.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `min_severity` | `info` \| `warning` \| `critical` | `info` |
| `limit` | integer (≥ 1) | `100` |

**Response**

| Field | Type |
|---|---|
| `check` | string |
| `scanned` | integer |
| `findings` | list of object [`data_crm_lead_integrity.findings[]`](#data_crm_lead_integrityfindings) |
| `truncated` | boolean |

<a id="data_crm_lead_integrityfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `model` | string |
| `record_id` | integer |
| `record_name` | string |
| `rule` | string |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |
| `age_days` | integer (optional) |

### `data_order_invoice_mismatch`

Find confirmed sales orders (sale.order in state sale, ordered in the last `confirmed_within_days` days) whose invoicing contradicts their lines: lines invoiced beyond the ordered and delivered quantity (over_invoiced), lines delivered in full with nothing invoiced (delivered_not_invoiced), or an order marked fully invoiced that still has quantities to invoice (invoiced_status_with_open_qty). One finding per order and rule; age_days is the order's age. Findings are sorted by severity, then age.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `confirmed_within_days` | integer (≥ 1) | `365` |
| `min_severity` | `info` \| `warning` \| `critical` | `info` |
| `limit` | integer (≥ 1) | `100` |

**Response**

| Field | Type |
|---|---|
| `check` | string |
| `scanned` | integer |
| `findings` | list of object [`data_order_invoice_mismatch.findings[]`](#data_order_invoice_mismatchfindings) |
| `truncated` | boolean |

<a id="data_order_invoice_mismatchfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `model` | string |
| `record_id` | integer |
| `record_name` | string |
| `rule` | string |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |
| `age_days` | integer (optional) |

### `data_stale_drafts`

Find payments (account.payment) and journal entries (account.move) still in draft more than `older_than_days` days after they were created (stale_draft). A draft dated on or before its company's lock date cannot be posted with that date (draft_before_lock_date, critical). Entries scheduled for automatic posting on a future date are skipped. `scanned` counts every draft payment and entry; age_days is the draft's age. Findings are sorted by severity, then age.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `older_than_days` | integer (≥ 1) | `14` |
| `min_severity` | `info` \| `warning` \| `critical` | `info` |
| `limit` | integer (≥ 1) | `100` |

**Response**

| Field | Type |
|---|---|
| `check` | string |
| `scanned` | integer |
| `findings` | list of object [`data_stale_drafts.findings[]`](#data_stale_draftsfindings) |
| `truncated` | boolean |

<a id="data_stale_draftsfindings"></a>
**`findings[]`**

| Field | Type |
|---|---|
| `model` | string |
| `record_id` | integer |
| `record_name` | string |
| `rule` | string |
| `severity` | `info` \| `warning` \| `critical` |
| `detail` | string |
| `age_days` | integer (optional) |

## Other
