# Tool reference

!!! note "Generated file"
    This file is generated from the code with
    `uv run python -m odoo_mcp.reference`. Do not edit it by hand: change the
    tool's docstring or models and regenerate it.

Every tool is read-only. Dates and times are in UTC.

## Instance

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

### `overdue_activities`

List overdue activities (mail.activity): follow-ups, to-dos and reminders someone had to do that are still open with a deadline at least `min_days` days in the past. Groups them by assignee, by record type (opportunity, sales order, invoice...) and by activity type, with the oldest of each group. `user` filters by the assignee's name. `system_overdue` counts the overdue activities of Administrator and OdooBot (automatic tasks and Odoo reminders), and `exclude_system` leaves them out to see only the team's. At most `limit` activities, oldest first.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `min_days` | integer (≥ 1) | `1` |
| `user` | string | `` |
| `limit` | integer (≥ 1) | `50` |
| `exclude_system` | boolean | `False` |

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `open_activities` | integer |
| `overdue_count` | integer |
| `unassigned` | integer |
| `system_overdue` | integer |
| `excluded_system` | boolean |
| `by_user` | list of object [`overdue_activities.by_user[]`](#overdue_activitiesby_user) |
| `by_record_type` | list of object [`overdue_activities.by_record_type[]`](#overdue_activitiesby_record_type) |
| `by_activity_type` | list of object [`overdue_activities.by_activity_type[]`](#overdue_activitiesby_activity_type) |
| `activities` | list of object [`overdue_activities.activities[]`](#overdue_activitiesactivities) |

<a id="overdue_activitiesby_user"></a>
**`by_user[]`**

| Field | Type |
|---|---|
| `name` | string |
| `count` | integer |
| `oldest_days` | integer |

<a id="overdue_activitiesby_record_type"></a>
**`by_record_type[]`**

| Field | Type |
|---|---|
| `name` | string |
| `count` | integer |
| `oldest_days` | integer |

<a id="overdue_activitiesby_activity_type"></a>
**`by_activity_type[]`**

| Field | Type |
|---|---|
| `name` | string |
| `count` | integer |
| `oldest_days` | integer |

<a id="overdue_activitiesactivities"></a>
**`activities[]`**

| Field | Type |
|---|---|
| `id` | integer |
| `record_type` | string |
| `model` | string |
| `record` | string (optional) |
| `res_id` | integer |
| `summary` | string (optional) |
| `activity_type` | string (optional) |
| `assigned_to` | string (optional) |
| `system_user` | boolean |
| `deadline` | date |
| `days_overdue` | integer |

## CRM

### `crm_pipeline_health`

Review the open CRM opportunities and flag those with problems: no planned activity (no_activity), overdue activity (overdue_activity), expected closing date in the past (past_close_date), no changes in more than `stale_days` days (stale), 0% probability but still open (zero_probability) and no source (no_source). Returns the count per problem, a summary per salesperson and at most `limit` opportunities, those with the most problems and revenue first. Separately, won_without_sale lists won opportunities without any confirmed sales order, with the states of their orders.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `stale_days` | integer (≥ 1) | `30` |
| `limit` | integer (≥ 1) | `50` |

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `stale_days` | integer |
| `open_opportunities` | integer |
| `problem_counts` | dict `no_activity` \| `overdue_activity` \| `past_close_date` \| `stale` \| `zero_probability` \| `no_source` → integer |
| `by_salesperson` | list of object [`crm_pipeline_health.by_salesperson[]`](#crm_pipeline_healthby_salesperson) |
| `issues_count` | integer |
| `issues` | list of object [`crm_pipeline_health.issues[]`](#crm_pipeline_healthissues) |
| `won_without_sale` | list of object [`crm_pipeline_health.won_without_sale[]`](#crm_pipeline_healthwon_without_sale) |

<a id="crm_pipeline_healthby_salesperson"></a>
**`by_salesperson[]`**

| Field | Type |
|---|---|
| `salesperson` | string (optional) |
| `open_opportunities` | integer |
| `with_problems` | integer |
| `expected_revenue` | number |

<a id="crm_pipeline_healthissues"></a>
**`issues[]`**

| Field | Type |
|---|---|
| `id` | integer |
| `name` | string |
| `customer` | string (optional) |
| `salesperson` | string (optional) |
| `stage` | string (optional) |
| `expected_revenue` | number |
| `probability` | number |
| `problems` | list of `no_activity` \| `overdue_activity` \| `past_close_date` \| `stale` \| `zero_probability` \| `no_source` |
| `next_activity_date` | date (optional) |
| `close_date` | date (optional) |
| `last_update` | datetime |
| `days_without_update` | integer |
| `source` | string (optional) |

<a id="crm_pipeline_healthwon_without_sale"></a>
**`won_without_sale[]`**

| Field | Type |
|---|---|
| `id` | integer |
| `name` | string |
| `customer` | string (optional) |
| `salesperson` | string (optional) |
| `expected_revenue` | number |
| `closed_at` | datetime (optional) |
| `order_states` | list of string |

### `crm_win_loss_analysis`

Analyze won, lost and open CRM opportunities: totals, win rate (won over won plus lost), expected revenue of won ones and median days to win, broken down by salesperson and by source. Includes loss reasons with their share and the lost opportunities without a recorded reason (at most `limit`, most recent first). With `days`, only those won or lost in the last N days and the open ones created in that period; by default, the whole history.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `days` | integer (≥ 1) (optional) | — |
| `limit` | integer (≥ 1) | `30` |

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `since` | date (optional) |
| `won` | integer |
| `lost` | integer |
| `open` | integer |
| `win_rate` | number (optional) |
| `won_revenue` | number |
| `median_days_to_win` | number (optional) |
| `by_salesperson` | list of object [`crm_win_loss_analysis.by_salesperson[]`](#crm_win_loss_analysisby_salesperson) |
| `by_source` | list of object [`crm_win_loss_analysis.by_source[]`](#crm_win_loss_analysisby_source) |
| `lost_reasons` | list of object [`crm_win_loss_analysis.lost_reasons[]`](#crm_win_loss_analysislost_reasons) |
| `lost_without_reason_count` | integer |
| `lost_without_reason` | list of object [`crm_win_loss_analysis.lost_without_reason[]`](#crm_win_loss_analysislost_without_reason) |

<a id="crm_win_loss_analysisby_salesperson"></a>
**`by_salesperson[]`**

| Field | Type |
|---|---|
| `name` | string |
| `won` | integer |
| `lost` | integer |
| `open` | integer |
| `win_rate` | number (optional) |
| `won_revenue` | number |
| `median_days_to_win` | number (optional) |

<a id="crm_win_loss_analysisby_source"></a>
**`by_source[]`**

| Field | Type |
|---|---|
| `name` | string |
| `won` | integer |
| `lost` | integer |
| `open` | integer |
| `win_rate` | number (optional) |
| `won_revenue` | number |
| `median_days_to_win` | number (optional) |

<a id="crm_win_loss_analysislost_reasons"></a>
**`lost_reasons[]`**

| Field | Type |
|---|---|
| `reason` | string |
| `count` | integer |
| `share` | number |

<a id="crm_win_loss_analysislost_without_reason"></a>
**`lost_without_reason[]`**

| Field | Type |
|---|---|
| `id` | integer |
| `name` | string |
| `salesperson` | string (optional) |
| `source` | string (optional) |
| `closed_on` | date (optional) |

## Sales

### `sales_quotations_by_salesperson`

Count each salesperson's quotations (sale.order): total and untaxed amount per state (draft, sent, sale = confirmed, cancel), conversion rate (confirmed over non-cancelled), how many the salesperson created themselves, a breakdown by creation month and their pending quotations (draft or sent), flagging those past their validity date. `salesperson` filters by part of the salesperson's name; `days` limits to those created in the last N days (by default, all). Returns at most `limit` pending quotations per salesperson, oldest first.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `salesperson` | string (optional) | — |
| `days` | integer (≥ 1) (optional) | — |
| `limit` | integer (≥ 1) | `10` |

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `since` | date (optional) |
| `salesperson_filter` | string (optional) |
| `quotations` | integer |
| `salespeople` | list of object [`sales_quotations_by_salesperson.salespeople[]`](#sales_quotations_by_salespersonsalespeople) |

<a id="sales_quotations_by_salespersonsalespeople"></a>
**`salespeople[]`**

| Field | Type |
|---|---|
| `user_id` | integer (optional) |
| `salesperson` | string |
| `total` | integer |
| `total_amount` | number |
| `by_state` | dict string → object [`sales_quotations_by_salesperson.salespeople[].by_state{}`](#sales_quotations_by_salespersonsalespeopleby_state) |
| `conversion_rate` | number (optional) |
| `created_by_self` | integer |
| `pending_count` | integer |
| `pending_amount` | number |
| `expired_count` | integer |
| `by_month` | dict string → integer |
| `pending` | list of object [`sales_quotations_by_salesperson.salespeople[].pending[]`](#sales_quotations_by_salespersonsalespeoplepending) |

<a id="sales_quotations_by_salespersonsalespeopleby_state"></a>
**`salespeople[].by_state{}`**

| Field | Type |
|---|---|
| `count` | integer |
| `amount` | number |

<a id="sales_quotations_by_salespersonsalespeoplepending"></a>
**`salespeople[].pending[]`**

| Field | Type |
|---|---|
| `id` | integer |
| `name` | string |
| `customer` | string (optional) |
| `state` | string |
| `amount_untaxed` | number |
| `date_order` | datetime (optional) |
| `validity_date` | date (optional) |
| `expired` | boolean |

### `list_uninvoiced_orders`

List confirmed sales orders that still have an amount to invoice (invoice_status = "to invoice") and are older than `min_days` days. Classifies each order as never_invoiced (no invoice at all) or partially_invoiced and details the pending lines with their untaxed amount. Returns totals per category and at most `limit` orders, largest pending amount first.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `min_days` | integer (≥ 0) | `30` |
| `limit` | integer (≥ 1) | `30` |

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `min_days` | integer |
| `totals` | dict `never_invoiced` \| `partially_invoiced` → object [`list_uninvoiced_orders.totals{}`](#list_uninvoiced_orderstotals) |
| `orders_count` | integer |
| `orders` | list of object [`list_uninvoiced_orders.orders[]`](#list_uninvoiced_ordersorders) |

<a id="list_uninvoiced_orderstotals"></a>
**`totals{}`**

| Field | Type |
|---|---|
| `orders` | integer |
| `pending_amount_untaxed` | number |

<a id="list_uninvoiced_ordersorders"></a>
**`orders[]`**

| Field | Type |
|---|---|
| `id` | integer |
| `name` | string |
| `category` | `never_invoiced` \| `partially_invoiced` |
| `date_order` | datetime |
| `days_open` | integer |
| `customer` | string (optional) |
| `salesperson` | string (optional) |
| `amount_untaxed` | number |
| `amount_invoiced` | number |
| `pending_amount_untaxed` | number |
| `pending_lines` | list of object [`list_uninvoiced_orders.orders[].pending_lines[]`](#list_uninvoiced_ordersorderspending_lines) |

<a id="list_uninvoiced_ordersorderspending_lines"></a>
**`orders[].pending_lines[]`**

| Field | Type |
|---|---|
| `product` | string (optional) |
| `description` | string |
| `quantity` | number |
| `amount_untaxed` | number |

## Accounting

### `draft_accounting_entries`

Find payments and journal entries left in draft. Draft payments neither move the bank nor pay their invoice; draft vendor bills and entries do not count in the books. Flags those created more than `min_days` days ago (stale_draft) and those with automatic posting whose date passed without posting (auto_post_overdue). Scheduled entries with a future date, such as deferred revenue, are counted apart because they are normal. Groups drafts by type and journal, and lists open activities on payments no longer in draft, which are leftovers. At most `limit` rows per list, oldest first.

**Parameters**

| Parameter | Type | Default |
|---|---|---|
| `min_days` | integer (≥ 0) | `7` |
| `limit` | integer (≥ 1) | `50` |

**Response**

| Field | Type |
|---|---|
| `checked_at` | datetime |
| `min_days` | integer |
| `draft_payments` | integer |
| `draft_payments_amount` | number |
| `draft_moves` | integer |
| `scheduled_count` | integer |
| `scheduled_amount` | number |
| `problem_counts` | dict `auto_post_overdue` \| `stale_draft` → integer |
| `by_type` | list of object [`draft_accounting_entries.by_type[]`](#draft_accounting_entriesby_type) |
| `entries_count` | integer |
| `entries` | list of object [`draft_accounting_entries.entries[]`](#draft_accounting_entriesentries) |
| `stale_payment_activities_count` | integer |
| `stale_payment_activities` | list of object [`draft_accounting_entries.stale_payment_activities[]`](#draft_accounting_entriesstale_payment_activities) |

<a id="draft_accounting_entriesby_type"></a>
**`by_type[]`**

| Field | Type |
|---|---|
| `move_type` | string |
| `journal` | string |
| `count` | integer |
| `amount` | number |

<a id="draft_accounting_entriesentries"></a>
**`entries[]`**

| Field | Type |
|---|---|
| `kind` | `payment` \| `move` |
| `id` | integer |
| `reference` | string (optional) |
| `move_type` | string |
| `journal` | string |
| `partner` | string (optional) |
| `amount` | number |
| `date` | date (optional) |
| `created_at` | datetime (optional) |
| `created_by` | string (optional) |
| `days_old` | integer |
| `problem` | `auto_post_overdue` \| `stale_draft` |

<a id="draft_accounting_entriesstale_payment_activities"></a>
**`stale_payment_activities[]`**

| Field | Type |
|---|---|
| `id` | integer |
| `summary` | string (optional) |
| `payment` | string |
| `payment_state` | string |
| `assigned_to` | string (optional) |
| `deadline` | date (optional) |

## Other
