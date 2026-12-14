"""Walk the Contacts list for Admin and Sales (features/contacts.md). Expected counts come from the walk site.

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_contacts.py <out dir> [function ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, pin, settle, sidebar_link  # noqa: E402

fw = FeatureWalk("contacts", "Contacts", Path(sys.argv[1]))
w = fw.w
w.change("list", "Contacts list", "Admin opens Contact from the sidebar and sees every contact.")
w.change("sales-mine", "Sales: Assigned to Me", "A Sales user starts on Assigned to Me: only contacts assigned to them.")
w.change("sales-all", "Sales: All", "All shows every contact.")

facts = fw.db("contacts_facts", f"""
import json, frappe
sales = {fw.user("Sales")!r}
print(json.dumps({{"total": frappe.db.count("CRM Contacts"),
                  "mine": frappe.db.count("CRM Contacts", {{"assigned_sales": sales}})}}))
""")


def cards(page):
    return page.locator('[role="button"][aria-label]').filter(has=page.locator("strong, p, span"))


def card_count(page, expect_at_least: int = 1, timeout_ms: int = 15000) -> int:
    """Wait for the list to fill (it loads all at once) and return the number of contact cards."""
    last = -1
    for _ in range(timeout_ms // 500):
        n = cards(page).count()
        if n >= expect_at_least and n == last:
            return n
        last = n
        page.wait_for_timeout(500)
    return cards(page).count()


def admin() -> None:
    role, user = "Admin", fw.user("Admin")
    with fw.session(role) as page:
        w.step(page, "list", "after", role, user, "Open Contact from the sidebar.", click=sidebar_link(page, "Contact"))
        settle(page, 2000)
        n = card_count(page, min(facts["total"], 1))
        w.check("list", role, f"every contact ({facts['total']})", f"{n} cards", n == facts["total"])
        w.step(page, "list", "after", role, user, f"Contacts as Admin: {n} cards.",
                pins=[pin(cards(page).first, "One card per contact: name, company, last meeting", "info")] if n else [])


def sales() -> None:
    role, user = "Sales", fw.user("Sales")
    with fw.session(role) as page:
        sidebar_link(page, "Contact").click()
        settle(page, 2000)
        mine_tab = page.get_by_role("tab", name="Assigned to Me")
        n = card_count(page, min(facts["mine"], 1))
        w.check("sales-mine", role, f"Assigned to Me = contacts assigned to them ({facts['mine']})", f"{n} cards",
                n == facts["mine"])
        w.step(page, "sales-mine", "after", role, user, f"Sales starts on Assigned to Me: {n} contacts.",
               pins=[pin(mine_tab, "Default tab", "info")] if mine_tab.count() else [])
        all_tab = page.get_by_role("tab", name="All", exact=True)
        w.step(page, "sales-all", "after", role, user, "Switch to All.", click=all_tab)
        settle(page, 2000)
        n = card_count(page, min(facts["total"], 1))
        w.check("sales-all", role, f"All = every contact ({facts['total']})", f"{n} cards", n == facts["total"])
        w.step(page, "sales-all", "after", role, user, f"All: {n} contacts.")


fw.run([("list", admin), ("sales-mine", sales)], only=set(sys.argv[2:]) or None)
fw.finish()
