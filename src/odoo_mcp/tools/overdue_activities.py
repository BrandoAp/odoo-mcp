"""Overdue activities (mail.activity): follow-ups nobody did.

An activity is open while it exists in `mail.activity`: when it is marked as done,
Odoo 18 archives it (`active` False), so a normal search only sees open ones. It is
overdue once its `date_deadline` (a `date` field) has passed. The record type comes from
`res_model_id` (the model's readable name) and the record from `res_name`.

Many overdue activities belong to system users: Administrator (`base.user_admin`) gets
automatic tasks and OdooBot (`base.user_root`) gets Odoo's reminders, such as tax
reports. They are looked up by XML id, and `exclude_system` leaves them out.
"""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from odoo_mcp.clients.odoo import OdooClient, get_client, parse_date
from odoo_mcp.schemas.overdue_activities import (
    ActivityGroup,
    OverdueActivitiesReport,
    OverdueActivity,
)
from odoo_mcp.schemas.params import Positive

FIELDS = [
    "res_model",
    "res_model_id",
    "res_name",
    "res_id",
    "summary",
    "activity_type_id",
    "user_id",
    "date_deadline",
]
UNASSIGNED = "Unassigned"
SYSTEM_USERS = ["user_root", "user_admin"]


def _groups(activities: list[OverdueActivity], key: str) -> list[ActivityGroup]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for activity in activities:
        grouped[getattr(activity, key) or UNASSIGNED].append(activity.days_overdue)
    return sorted(
        (ActivityGroup(name=n, count=len(d), oldest_days=max(d)) for n, d in grouped.items()),
        key=lambda g: (-g.count, g.name),
    )


async def overdue_activities(
    client: OdooClient,
    min_days: int = 1,
    user: str = "",
    limit: int = 50,
    exclude_system: bool = False,
    now: datetime | None = None,
) -> OverdueActivitiesReport:
    now = now or datetime.now(UTC)
    today = now.date()
    cutoff = today - timedelta(days=max(min_days, 1) - 1)
    domain: list[Any] = [["date_deadline", "<", cutoff.isoformat()]]
    if user:
        domain.append(["user_id.name", "ilike", user])
    open_count = await client.execute_kw(
        "mail.activity", "search_count", [[["user_id.name", "ilike", user]] if user else []]
    )
    system_ids = {
        row["res_id"]
        for row in await client.execute_kw(
            "ir.model.data",
            "search_read",
            [[["module", "=", "base"], ["model", "=", "res.users"], ["name", "in", SYSTEM_USERS]]],
            {"fields": ["res_id"]},
        )
    }
    rows: list[dict[str, Any]] = await client.execute_kw(
        "mail.activity",
        "search_read",
        [domain],
        {"fields": FIELDS, "order": "date_deadline asc, id asc"},
    )

    activities: list[OverdueActivity] = []
    system_overdue = 0
    for row in rows:
        deadline = parse_date(row["date_deadline"])
        if deadline is None:
            continue
        system_user = bool(row["user_id"]) and row["user_id"][0] in system_ids
        system_overdue += system_user
        if exclude_system and system_user:
            continue
        activities.append(
            OverdueActivity(
                id=row["id"],
                record_type=row["res_model_id"][1] if row["res_model_id"] else row["res_model"],
                model=row["res_model"],
                record=row["res_name"] or None,
                res_id=row["res_id"],
                summary=row["summary"] or None,
                activity_type=row["activity_type_id"][1] if row["activity_type_id"] else None,
                assigned_to=row["user_id"][1] if row["user_id"] else None,
                system_user=system_user,
                deadline=deadline,
                days_overdue=(today - deadline).days,
            )
        )

    return OverdueActivitiesReport(
        checked_at=now,
        open_activities=open_count,
        overdue_count=len(activities),
        unassigned=sum(a.assigned_to is None for a in activities),
        system_overdue=system_overdue,
        excluded_system=exclude_system,
        by_user=_groups(activities, "assigned_to"),
        by_record_type=_groups(activities, "record_type"),
        by_activity_type=_groups(activities, "activity_type"),
        activities=activities[:limit],
    )


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="overdue_activities")
    async def overdue_activities_tool(
        min_days: Positive = 1,
        user: str = "",
        limit: Positive = 50,
        exclude_system: bool = False,
    ) -> OverdueActivitiesReport:
        """List overdue activities (mail.activity): follow-ups, to-dos and reminders
        someone had to do that are still open with a deadline at least `min_days` days
        in the past. Groups them by assignee, by record type (opportunity, sales order,
        invoice...) and by activity type, with the oldest of each group. `user` filters
        by the assignee's name. `system_overdue` counts the overdue activities of
        Administrator and OdooBot (automatic tasks and Odoo reminders), and
        `exclude_system` leaves them out to see only the team's. At most `limit`
        activities, oldest first."""
        return await overdue_activities(get_client(), min_days, user, limit, exclude_system)
