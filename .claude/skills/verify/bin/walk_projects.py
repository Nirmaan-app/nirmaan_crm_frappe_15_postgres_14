"""Walk the Projects table for each role (features/projects.md). Expected counts come from the walk site.

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_projects.py <out dir> [function ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, csv_rows, pin, settle, sidebar_link, wait_badge  # noqa: E402

fw = FeatureWalk("projects", "Projects", Path(sys.argv[1]))
w = fw.w
SEARCH = "tower"
w.change("list", "Projects table per role", "Admin, Estimations User and Lead see every project; Sales only their own.")
w.change("sales-column", "No Sales column for Sales", "The Sales column is hidden for Sales users.")
w.change("search", "Search", f"Searching '{SEARCH}' matches name, company, status, owner, sales, contact, city, remarks.")
w.change("expand", "Expand a project's estimations", "A row's arrow opens its estimations under the row.")
w.change("bcs-filter", "BCS Status filter", "BCS Status = Done keeps projects with a BCS estimation at Done.")
w.change("export", "Export Projects List", "The export downloads every row the table matches.")

FIELDS = ["boq_name", "company", "boq_status", "owner", "assigned_sales", "contact", "city", "remarks"]
facts = fw.db("projects_facts", f"""
import json, frappe
seen = {{}}
for role, user in {dict((r, fw.user(r)) for r in ("Admin", "Sales", "Estimations User", "Estimations Lead"))!r}.items():
    frappe.set_user(user)
    seen[role] = len(frappe.get_list("CRM BOQ", pluck="name", limit=0))
frappe.set_user("Administrator")
q = {SEARCH!r}
search = len(frappe.get_all("CRM BOQ", or_filters=[[f, "like", f"%{{q}}%"] for f in {FIELDS!r}], pluck="name"))
bcs_done = len(set(frappe.get_all("CRM Project Estimation", filters={{"document_type": "BCS", "status": "Done"}},
                                  pluck="parent_project")))
print(json.dumps({{"seen": seen, "search": search, "bcs_done": bcs_done}}))
""")


def admin() -> None:
    role, user = "Admin", fw.user("Admin")
    with fw.session(role) as page:
        w.step(page, "list", "after", role, user, "Open Projects from the sidebar.", click=sidebar_link(page, "Projects"))
        n = wait_badge(page, "Projects")
        w.check("list", role, f"count = {facts['seen'][role]} (what Admin may see)", str(n), n == facts["seen"][role])
        first = page.locator('a[href^="/boqs/boq?id="]').first
        arrow = page.locator("div.grid").filter(has=first).first.locator("button").first
        w.step(page, "expand", "after", role, user, f"{n} projects. Expand the first row's estimations.", click=arrow)
        settle(page, 1200)
        panel = page.locator("div.shadow-inner").first
        w.check("expand", role, "the estimations panel opens under the row",
                "open" if panel.count() else "not shown", panel.count() > 0)
        w.step(page, "expand", "after", role, user, "The row's estimations, opened under it.",
               pins=[pin(panel, "Estimations of this project", "info")] if panel.count() else [])
        arrow.click()
        box = page.get_by_placeholder("Search Projects...")
        box.fill(SEARCH)
        settle(page, 1500)
        n = wait_badge(page, "Projects")
        w.check("search", role, f"'{SEARCH}' matches {facts['search']} (DB, same fields)", str(n), n == facts["search"])
        w.step(page, "search", "after", role, user, f"Search '{SEARCH}': {n} projects.")
        box.fill("")
        settle(page, 1200)
        bcs = page.get_by_role("button", name="BCS Status")
        w.step(page, "bcs-filter", "after", role, user, "Open the BCS Status filter.", click=bcs)
        page.get_by_role("option").filter(has_text="Done").first.click()
        page.keyboard.press("Escape")
        settle(page, 1500)
        n = wait_badge(page, "Projects")
        w.check("bcs-filter", role, f"BCS Done keeps {facts['bcs_done']} projects (DB)", str(n), n == facts["bcs_done"])
        w.step(page, "bcs-filter", "after", role, user, f"BCS Status = Done: {n} projects.")
        page.get_by_role("button", name="Clear estimation filters").click()
        settle(page, 1200)
        with page.expect_download(timeout=30_000) as dl:
            page.get_by_role("button", name="Export Projects List").click()
        path = fw.out / "projects_export.csv"
        dl.value.save_as(path)
        rows = csv_rows(path)
        w.check("export", role, f"CSV has every project ({facts['seen'][role]})", f"{rows} rows",
                rows == facts["seen"][role])


def other_roles() -> None:
    for role in ("Sales", "Estimations User", "Estimations Lead"):
        user = fw.user(role)
        with fw.session(role) as page:
            sidebar_link(page, "Projects").click()
            n = wait_badge(page, "Projects")
            w.check("list", role, f"count = {facts['seen'][role]} (what {role} may see)", str(n),
                    n == facts["seen"][role])
            sales_col = page.locator('button[title="Sales"]').count() > 0
            if role == "Sales":
                w.check("sales-column", role, "no Sales column", "shown" if sales_col else "hidden", not sales_col)
            w.step(page, "list", "after", role, user, f"Projects as {role}: {n}."
                   + (" No Sales column." if role == "Sales" and not sales_col else ""))


fw.run([("list", admin), ("list", other_roles)], only=set(sys.argv[2:]) or None)
fw.finish()
