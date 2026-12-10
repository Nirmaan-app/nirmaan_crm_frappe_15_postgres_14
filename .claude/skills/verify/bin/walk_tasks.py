"""Walk the Tasks counters for each role and the Calendar (features/tasks.md). Counts come from the walk site.

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_tasks.py <out dir> [function ...]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, pin, settle, sidebar_link  # noqa: E402

fw = FeatureWalk("tasks", "Tasks", Path(sys.argv[1]))
w = fw.w
w.change("counters", "Tasks counters", "All / Pending / Completed for the last 30 days match the user's tasks.")
w.change("pending-label", "What Pending counts", "Pending counts status Scheduled only.")
w.change("roles", "Tasks per role", "Admin's counters cover every task; others only their own.")
w.change("calendar", "Calendar", "Home's Calendar button opens Calendar Tasks.")

ROLES = ("Admin", "Sales", "Estimations User", "Estimations Lead")
DB = """
import json, sys, frappe
user, start, end = sys.argv[1:4]
frappe.set_user(user)
rows = frappe.get_list("CRM Task", fields=["status"], filters=[["start_date", "between", [start, end]]], limit=0)
statuses = {}
for r in rows:
    statuses[r.status or ""] = statuses.get(r.status or "", 0) + 1
print(json.dumps({"all": len(rows), "scheduled": statuses.get("Scheduled", 0),
                  "completed": statuses.get("Completed", 0), "statuses": statuses}))
"""


def counter(page, label: str) -> int | None:
    """The big number in the card whose label is `label` (All / Pending / Completed)."""
    lab = page.locator("p").filter(has_text=re.compile(rf"^\s*{label}\s*$")).first
    if not lab.count():
        return None
    num = lab.locator("xpath=preceding-sibling::p[1]")
    text = num.inner_text().strip() if num.count() else ""
    return int(text) if text.isdigit() else None


def counters_for(role: str) -> None:
    user = fw.user(role)
    with fw.session(role) as page:
        w.step(page, "counters", "after", role, user, "Open Tasks from the sidebar.", click=sidebar_link(page, "Tasks"))
        settle(page, 2500)
        q = parse_qs(urlparse(page.url).query)
        start, end = q.get("from", [""])[0], q.get("to", [""])[0]
        facts = fw.db(f"tasks_{role.replace(' ', '_').lower()}", DB, user, start, end)
        seen = {label: counter(page, label) for label in ("All", "Pending", "Completed")}
        cid = "counters" if role in ("Admin", "Sales") else "roles"
        w.check(cid, role, f"{start}..{end}: All {facts['all']}", f"All {seen['All']}", seen["All"] == facts["all"])
        w.check(cid, role, f"Pending = Scheduled ({facts['scheduled']})", f"Pending {seen['Pending']}",
                seen["Pending"] == facts["scheduled"])
        w.check(cid, role, f"Completed ({facts['completed']})", f"Completed {seen['Completed']}",
                seen["Completed"] == facts["completed"])
        pins = []
        other = facts["all"] - facts["scheduled"] - facts["completed"]
        if role == "Admin":
            mix = ", ".join(f"{k or '(empty)'} {v}" for k, v in sorted(facts["statuses"].items()))
            w.check("pending-label", role, "record the status mix behind the counters", mix, True, kind="info")
            if other:
                lab = page.locator("p").filter(has_text=re.compile(r"^\s*Pending\s*$")).first
                pins.append(pin(lab.locator("xpath=.."), f"{other} task(s) in the range are neither Scheduled nor "
                                                         f"Completed ({mix}); they count in All only. 'Pending' "
                                                         "counts Scheduled, not status Pending.", "should"))
        w.step(page, cid, "after", role, user,
               f"Tasks as {role} ({start}..{end}): All {seen['All']}, Pending {seen['Pending']}, "
               f"Completed {seen['Completed']}.", pins=pins)


def admin() -> None:
    counters_for("Admin")


def others() -> None:
    for role in ROLES[1:]:
        counters_for(role)


def calendar() -> None:
    role, user = "Sales", fw.user("Sales")
    with fw.session(role) as page:
        settle(page, 2000)
        w.step(page, "calendar", "after", role, user, "Open Calendar from Home's header.",
               click=page.get_by_role("button", name="Calendar", exact=True))
        settle(page, 2000)
        heading = page.get_by_text("Calendar Tasks", exact=True)
        w.check("calendar", role, "Calendar Tasks opens", page.url.replace(page.crm_base, ""),
                heading.count() > 0 and "/calendar" in page.url)
        w.step(page, "calendar", "after", role, user, "Calendar Tasks: the month view.",
               pins=[pin(heading, "Calendar Tasks", "info")] if heading.count() else [])


fw.run([("counters", admin), ("roles", others), ("calendar", calendar)], only=set(sys.argv[2:]) or None)
fw.finish()
