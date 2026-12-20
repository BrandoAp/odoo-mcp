# Business rules

Each tool reads standard Odoo 18 models and applies a rule based on how Odoo itself
defines those fields. This page lists, per tool, the models and fields it reads, each
rule with its severity, and the public Odoo documentation or source code that justifies
it. Severity means:

- **critical**: the data is broken, or the server is unsafe; act on it.
- **warning**: a process is probably broken; review it.
- **info**: worth knowing, often harmless.

`data_*` tools return a `DataQualityReport` (see the [tool reference](tools.md)). Their
`min_severity` parameter drops findings below that level, and `limit` caps the list
after sorting by severity, then age.

## Instance configuration

### `ops_safety_check`

**Models:** `res.users` (`groups_id`), `ir.model.data` (`module`, `name`, `res_id`).

| Rule | Severity | When |
|---|---|---|
| `authentication_failed` | critical | `common.authenticate` rejects the configured database, login and API key. |
| `superuser_account` | critical | The user's XML id is `base.user_admin` or `base.user_root`. |
| `broad_write_group` | critical / warning / info | The user is in `base.group_system` or `base.group_erp_manager` (critical), `account.group_account_manager` or `sales_team.group_sale_manager` (warning), or `base.group_partner_manager` (info). |
| `insecure_transport` | warning | `ODOO_URL` is plain `http://` and the host is not local. |
| `user_not_readable` | warning | The user cannot read its own `res.users` record, so its groups are unknown. |

The verdict is `unsafe` with any critical finding, `review` with any warning, `safe`
otherwise. A failed login is reported as a finding, not raised as an error.

**Why:** Odoo grants rights through groups, identified by stable XML ids
([Security in Odoo](https://www.odoo.com/documentation/18.0/developer/reference/backend/security.html),
[Data files and XML ids](https://www.odoo.com/documentation/18.0/developer/reference/backend/data.html),
[base_groups.xml](https://github.com/odoo/odoo/blob/18.0/odoo/addons/base/security/base_groups.xml)).
The external API authenticates with an API key that carries the user's full rights
([External API](https://www.odoo.com/documentation/18.0/developer/reference/external_api.html)).

### `ops_module_inventory`

**Model:** `ir.module.module` in state `installed` (`name`, `shortdesc`, `author`,
`latest_version`, `license`).

The origin comes from `author`: `odoo` when it contains "Odoo S.A.", `oca` for the Odoo
Community Association, `other` for everyone else, in-house modules included. Counts
and findings cover every installed module; `origin` only chooses which are listed.

| Rule | Severity | When |
|---|---|---|
| `missing_author` | warning | A non-Odoo module declares no author. |
| `missing_version` | info | A non-Odoo module has no recorded version. |

`latest_version` is the version Odoo stored at the last install or upgrade (the form
labels it "Installed Version"). The tool does not compare it with the code on disk.

**Why:** a module's author, version and license come from its manifest
([Module manifests](https://www.odoo.com/documentation/18.0/developer/reference/backend/module.html),
[ir_module.py](https://github.com/odoo/odoo/blob/18.0/odoo/addons/base/models/ir_module.py)).

## System data

### `data_cron_config_audit`

**Models:** `ir.cron`, archived ones included (`cron_name`, `active`, `user_id`,
`model_id`, `interval_number`, `interval_type`, `nextcall`), `res.users`, `ir.model`.

| Rule | Severity | When |
|---|---|---|
| `inactive_user` | critical (active cron) / warning (archived) | `user_id` is an archived user. |
| `missing_model` | critical | `model_id` is empty or no longer in `ir.model`. |
| `high_frequency` | warning | Active, `interval_type = minutes` and `interval_number < min_interval_minutes`. |
| `archived_with_past_nextcall` | info | Archived and `nextcall` already passed: re-enabling it runs it at once. `age_days` counts days since `nextcall`. |

It checks configuration only, never failures or delays.

**Why:** a scheduled action runs its server action as `user_id`, on `model_id`, every
`interval_number` `interval_type`, starting at `nextcall`
([Scheduled actions](https://www.odoo.com/documentation/18.0/developer/reference/backend/actions.html#scheduled-actions-ir-cron),
[ir_cron.py](https://github.com/odoo/odoo/blob/18.0/odoo/addons/base/models/ir_cron.py)).

### `data_contact_email_quality`

**Model:** `res.partner`, active contacts (`message_bounce`, `email`,
`email_normalized`, `commercial_partner_id`, `display_name`).

| Rule | Severity | When |
|---|---|---|
| `bounced_email` | warning | `message_bounce >= min_bounces`. |
| `invalid_email` | warning | `email` is set but `email_normalized` is empty: Odoo could not parse it. |
| `duplicate_email` | info | The same `email_normalized` belongs to contacts with different `commercial_partner_id` (a company and its own contacts may share one). |

`scanned` counts contacts with an email. Addresses are read only to compare them and
never appear in the findings. The outgoing mail queue is not checked.

**Why:** `res.partner` inherits `mail.thread.blacklist`, which stores the bounce counter
and the normalized address
([Mixins and useful classes](https://www.odoo.com/documentation/18.0/developer/reference/backend/mixins.html),
[mail_thread_blacklist.py](https://github.com/odoo/odoo/blob/18.0/addons/mail/models/mail_thread_blacklist.py)).

### `data_orphan_activities`

**Models:** `mail.activity` (`res_model`, `res_id`, `res_name`, `user_id`,
`activity_type_id`, `create_date`), `ir.model`, `ir.model.fields`, `res.users` and the
models the activities point to.

| Rule | Severity | When |
|---|---|---|
| `missing_record` | critical | The record was deleted, or its model is no longer installed. |
| `archived_record` | warning | The model has an `active` field and the record is archived. |
| `inactive_assignee` | warning | `user_id` is an archived user. |
| `closed_record` | info | The record is closed: `sale.order` cancelled, `account.move` cancelled, `account.payment` cancelled or rejected, `crm.lead` in a won stage (`stage_id.is_won`). |

Each activity reports the worst problem of its record, plus `inactive_assignee` when it
applies. `age_days` is the activity's age. Due dates are not checked.

**Why:** an activity points to its record with the loose pair `res_model`/`res_id`,
which nothing updates when the record is archived or deleted, and Odoo 18 archives the
activity itself once it is done
([Activities](https://www.odoo.com/documentation/18.0/applications/essentials/activities.html),
[mail_activity.py](https://github.com/odoo/odoo/blob/18.0/addons/mail/models/mail_activity.py)).

## Business data

### `data_crm_lead_integrity`

**Model:** `crm.lead` of type `opportunity`. Open ones are active and have no stage
or a stage that is not won (`stage_id.is_won` false) (`name`, `user_id`, `partner_id`, `activity_ids`, `date_deadline`, `expected_revenue`,
`create_date`); won ones are in a won stage, `stage_id.is_won` true (`order_ids`,
`date_closed`). Lost opportunities are archived, so the default active filter leaves
them out. The tool does not use `won_status`, which may be missing from `crm.lead`.

| Rule | Severity | When |
|---|---|---|
| `no_salesperson` | warning | No `user_id`. |
| `no_customer` | warning | No `partner_id`. |
| `past_expected_close` | warning | `date_deadline` (Expected Closing, a `date`) is before today. `age_days` counts days since. |
| `won_without_order` | warning | Won, still active and no sales order in `order_ids`. Only when `sale_crm` is installed. `age_days` counts days since `date_closed`. |
| `no_next_activity` | info | No planned activity. |
| `zero_expected_revenue` | info | `expected_revenue` is 0. |

Except where noted, `age_days` is the opportunity's age.

**Why:** these are the fields the pipeline's kanban, forecast and activity views rely
on. Marking an opportunity won moves it to a stage flagged `is_won`; marking it lost
archives it ([CRM](https://www.odoo.com/documentation/18.0/applications/sales/crm.html),
[crm_lead.py](https://github.com/odoo/odoo/blob/18.0/addons/crm/models/crm_lead.py),
[sale_crm crm_lead.py](https://github.com/odoo/odoo/blob/18.0/addons/sale_crm/models/crm_lead.py)).

### `data_order_invoice_mismatch`

**Models:** `sale.order` in state `sale` with `date_order` within
`confirmed_within_days` (`name`, `date_order`, `invoice_status`) and its
`sale.order.line` rows without `display_type` (`product_uom_qty`, `qty_delivered`,
`qty_invoiced`, `qty_to_invoice`).

| Rule | Severity | When |
|---|---|---|
| `over_invoiced` | critical | A line has `qty_invoiced` above both the ordered and the delivered quantity. |
| `delivered_not_invoiced` | warning | A line is delivered in full (`qty_delivered >= product_uom_qty > 0`) with `qty_invoiced = 0`. |
| `invoiced_status_with_open_qty` | warning | The order's `invoice_status` is `invoiced` but a line still has `qty_to_invoice` other than 0. |

There is one finding per order and rule, with the number of lines in `detail`.
`age_days` is the order's age. `scanned` counts the confirmed orders in the window.

**Why:** Odoo derives `qty_to_invoice` from the product's invoicing policy (ordered or
delivered quantities) and the order's `invoice_status` from its lines
([Invoicing policy](https://www.odoo.com/documentation/18.0/applications/sales/sales/invoicing/invoicing_policy.html),
[sale_order_line.py](https://github.com/odoo/odoo/blob/18.0/addons/sale/models/sale_order_line.py),
[sale_order.py](https://github.com/odoo/odoo/blob/18.0/addons/sale/models/sale_order.py)).

### `data_stale_drafts`

**Models:** `account.payment` and `account.move` in state `draft` created before
`older_than_days` ago (`name`, `date`, `create_date`, `company_id`, plus `move_id` on
payments and `auto_post` on moves), and `res.company` (`fiscalyear_lock_date`,
`hard_lock_date`).

| Rule | Severity | When |
|---|---|---|
| `draft_before_lock_date` | critical | The draft's `date` is on or before its company's latest lock date: it cannot be posted with that date. |
| `stale_draft` | warning | Any other draft older than `older_than_days`. |

Moves with `auto_post` other than `no` and a future `date` are waiting on purpose and
are skipped. A move that belongs to a stale draft payment (its `move_id`) is reported
once, through the payment. `scanned` counts every draft payment and entry, whatever its
age. Activities are not checked.

**Why:** draft entries do not affect the ledger until posted, and lock dates forbid
posting on or before them
([Payments](https://www.odoo.com/documentation/18.0/applications/finance/accounting/payments.html),
[account_move.py](https://github.com/odoo/odoo/blob/18.0/addons/account/models/account_move.py),
[account_payment.py](https://github.com/odoo/odoo/blob/18.0/addons/account/models/account_payment.py),
[company.py](https://github.com/odoo/odoo/blob/18.0/addons/account/models/company.py)).
