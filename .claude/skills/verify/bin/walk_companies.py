"""Walk the Companies table for each role (features/companies.md). Expected counts come from the walk site.

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_companies.py <out dir> [function ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, csv_rows, has_sidebar, pin, settle, sidebar_link, wait_badge  # noqa: E402

fw = FeatureWalk("companies", "Companies", Path(sys.argv[1]))
w = fw.w
SEARCH = "inter"
w.change("list", "Companies table", "Admin opens Company from the sidebar; the count equals every company.")
w.change("search", "Search", f"Searching '{SEARCH}' matches name, nickname, city, sales, priority and type.")
w.change("sales-default", "Sales starts on own companies", "A Sales user starts filtered to companies assigned to "
                                                          "them; Clear filters returns to that default.")
w.change("export", "Export CSV", "Export CSV downloads every row the table matches.")
w.change("roles", "No Companies for Estimations", "Estimations User and Lead have no Company entry and are sent "
                                                   "to Home from /companies.")

FIELDS = ["company_name", "company_nick", "company_city", "assigned_sales", "priority", "company_type"]
facts = fw.db("companies_facts", f"""
import json, frappe
q = {SEARCH!r}
fields = {FIELDS!r}
total = frappe.db.count("CRM Company")
match = len(frappe.get_all("CRM Company", or_filters=[[f, "like", f"%{{q}}%"] for f in fields], pluck="name"))
sales = {fw.user("Sales")!r}
own = frappe.db.count("CRM Company", {{"assigned_sales": sales}})
print(json.dumps({{"total": total, "search": match, "own": own}}))
""")


def admin() -> None:
    role, user = "Admin", fw.user("Admin")
    with fw.session(role) as page:
        w.step(page, "list", "after", role, user, "Open Company from the sidebar.", click=sidebar_link(page, "Company"))
        n = wait_badge(page, "Companies")
        w.check("list", role, f"count = every company ({facts['total']})", str(n), n == facts["total"])
        box = page.get_by_placeholder("Search companies...")
        w.step(page, "list", "after", role, user, f"The table: {n} companies.",
               pins=[pin(page.locator("h2").filter(has_text="Companies").locator("xpath=.."),
                         f"Count {n}; the walk site has {facts['total']}", "info")])
        box.fill(SEARCH)
        settle(page, 1500)
        n = wait_badge(page, "Companies")
        w.check("search", role, f"'{SEARCH}' matches {facts['search']} (DB, same fields)", str(n), n == facts["search"])
        w.step(page, "search", "after", role, user, f"Search '{SEARCH}': {n} companies.")
        box.fill("")
        settle(page, 1200)
        with page.expect_download(timeout=30_000) as dl:
            page.get_by_role("button", name="Export CSV").click()
        path = fw.out / "companies_export.csv"
        dl.value.save_as(path)
        rows = csv_rows(path)
        w.check("export", role, f"CSV has every company ({facts['total']})", f"{rows} rows", rows == facts["total"])


def sales() -> None:
    role, user = "Sales", fw.user("Sales")
    with fw.session(role) as page:
        sidebar_link(page, "Company").click()
        settle(page, 1500)
        page.reload()  # the role is read from localStorage on first render; see the Gotchas
        settle(page, 1500)
        n = wait_badge(page, "Companies")
        w.check("sales-default", role, f"starts on own companies ({facts['own']})", str(n), n == facts["own"])
        clear = page.get_by_role("button", name="Clear filters")
        w.step(page, "sales-default", "after", role, user, f"Sales opens Companies filtered to their own: {n}.",
               click=clear if clear.count() else None)
        settle(page, 1200)
        after = wait_badge(page, "Companies")
        w.check("sales-default", role, f"Clear filters returns to the own-companies default ({facts['own']})",
                str(after), after == facts["own"])


def estimations() -> None:
    for role in ("Estimations User", "Estimations Lead"):
        user = fw.user(role)
        with fw.session(role) as page:
            settle(page, 1500)
            w.check("roles", role, "no Company in the sidebar", "has it" if has_sidebar(page, "Company") else "none",
                    not has_sidebar(page, "Company"))
            page.goto(page.crm_base + "/companies")
            settle(page, 1500)
            at = page.url.replace(page.crm_base, "") or "/"
            w.check("roles", role, "/companies sends to Home", at, at == "/" or at.startswith("/?"))
            w.step(page, "roles", "after", role, user, f"{role} typed /companies and is back on Home ({at}).")


fw.run([("list", admin), ("sales-default", sales), ("roles", estimations)], only=set(sys.argv[2:]) or None)
fw.finish()
