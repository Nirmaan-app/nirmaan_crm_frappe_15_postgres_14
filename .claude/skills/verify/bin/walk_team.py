"""Walk My Team and Specialization Management (packages) as Admin (features/team.md). Read-only.

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_team.py <out dir> [function ...]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, has_sidebar, pin, settle, sidebar_link  # noqa: E402

fw = FeatureWalk("team", "My Team and Packages", Path(sys.argv[1]))
w = fw.w
w.change("members", "Team Members", "My Team lists one card per CRM user.")
w.change("packages", "Specialization Management", "Lists one row per BOQ package with its assigned lead.")
w.change("roles", "Admin only", "Sales and Estimations users have no My Team entry.")

ROLE_LABEL = re.compile(r"(Admin User|Sales User|Estimate User|Estimate Lead|No Role)\s*$")
facts = fw.db("team_facts", """
import json, frappe
print(json.dumps({"members": frappe.db.count("CRM Users"), "packages": frappe.db.count("CRM BOQ Package")}))
""")


def admin() -> None:
    role, user = "Admin", fw.user("Admin")
    with fw.session(role) as page:
        w.step(page, "members", "after", role, user, "Open My Team from the sidebar.",
               click=sidebar_link(page, "My Team"))
        settle(page, 2500)
        members = page.get_by_role("button").filter(has_text=ROLE_LABEL)
        n = members.count()
        w.check("members", role, f"one card per CRM user ({facts['members']})", f"{n} cards", n == facts["members"])
        button = page.get_by_role("button", name=re.compile("Specialization Management"))
        w.step(page, "packages", "after", role, user, f"Team Members: {n} cards. Open Specialization Management.",
               click=button)
        settle(page, 2500)
        rows = page.locator("div.grid.grid-cols-12.items-center")  # data rows; the header row has no items-center
        n = rows.count()
        w.check("packages", role, f"one row per package ({facts['packages']})", f"{n} rows", n == facts["packages"])
        w.step(page, "packages", "after", role, user, f"Specialization Management: {n} packages with their lead.",
               pins=[pin(page.get_by_role("button", name="Add Package"), "Add Package (not clicked: read-only walk)",
                         "info")])


def others() -> None:
    for role in ("Sales", "Estimations User", "Estimations Lead"):
        with fw.session(role) as page:
            settle(page, 1500)
            w.check("roles", role, "no My Team in the sidebar", "has it" if has_sidebar(page, "My Team") else "none",
                    not has_sidebar(page, "My Team"))


fw.run([("members", admin), ("roles", others)], only=set(sys.argv[2:]) or None)
fw.finish()
