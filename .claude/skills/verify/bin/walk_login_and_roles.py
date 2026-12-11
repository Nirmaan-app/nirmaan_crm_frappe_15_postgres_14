"""Walk login, landing page, sidebar and page access for every CRM role (features/login-and-roles.md).

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_login_and_roles.py <out dir> [function ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, has_sidebar, pin, settle, sidebar_link  # noqa: E402

fw = FeatureWalk("login-and-roles", "Login and roles", Path(sys.argv[1]))
w = fw.w
w.change("login", "Sign in lands on Home", "Each role signs in through the login form and lands on its Home tab.")
w.change("sidebar", "Sidebar per role", "Admin, Sales, Estimations User and Lead each see their own sidebar entries.")
w.change("routes", "Pages a role may not open", "Typing a page a role may not open sends it back to Home.")
w.change("norole", "A login with no CRM role", "Gets no sidebar; record which pages it can still open by address.")

LABELS = ["Home", "My Team", "Company", "Contact", "Projects", "Tasks"]
SIDEBAR = {
    "Admin": LABELS,
    "Sales": ["Home", "Company", "Contact", "Projects", "Tasks"],
    "Estimations User": ["Home", "Projects", "Tasks"],
    "Estimations Lead": ["Home", "Projects", "Tasks"],
}
HOME_TAB = {"Admin": "estimations_review", "Sales": "sales_review",
            "Estimations User": "estimations_review", "Estimations Lead": "estimations_review"}
ROUTES = ["/companies", "/contacts", "/boqs", "/tasks", "/calendar", "/reports", "/team", "/team/packages"]
BLOCKED = {
    "Admin": set(),
    "Sales": {"/team", "/team/packages"},
    "Estimations User": {"/companies", "/contacts", "/reports", "/team", "/team/packages"},
    "Estimations Lead": {"/companies", "/contacts", "/reports", "/team", "/team/packages"},
}


def path_of(page) -> str:
    return page.url.replace(page.crm_base, "") or "/"


def roles() -> None:
    for role in SIDEBAR:
        user = fw.user(role)
        with fw.session(role) as page:
            settle(page, 2000)
            landed = path_of(page)
            w.check("login", role, f"lands on Home ?homeTab={HOME_TAB[role]}", landed,
                    landed.startswith("/") and f"homeTab={HOME_TAB[role]}" in landed)
            seen = [label for label in LABELS if has_sidebar(page, label)]
            ok = seen == SIDEBAR[role]
            w.check("sidebar", role, ", ".join(SIDEBAR[role]), ", ".join(seen) or "none", ok)
            w.step(page, "sidebar", "after", role, user, f"{role} after sign-in: sidebar shows {', '.join(seen)}.",
                   pins=[pin(sidebar_link(page, "Home").locator("xpath=ancestor::*[self::nav or self::aside][1]"),
                             f"{role} sidebar: {', '.join(seen)}", "info")] if seen else [])
            for route in ROUTES:
                page.goto(page.crm_base + route)
                settle(page, 1200)
                at = path_of(page)
                sent_home = at == "/" or at.startswith("/?")
                expect_blocked = route in BLOCKED[role]
                w.check("routes", role, f"{route}: {'sent to Home' if expect_blocked else 'opens'}",
                        f"{route} → {at}", sent_home == expect_blocked)


def norole() -> None:
    role, user = "No CRM role", fw.user("No CRM role")
    with fw.session(role) as page:
        settle(page, 2000)
        seen = [label for label in LABELS if has_sidebar(page, label)]
        w.check("norole", role, "no sidebar entries", ", ".join(seen) or "none", not seen)
        w.step(page, "norole", "after", role, user, "A login with no CRM role: Home with no sidebar entries.")
        opened = []
        for route in ["/companies", "/contacts", "/boqs", "/tasks", "/reports"]:
            page.goto(page.crm_base + route)
            settle(page, 1200)
            if path_of(page).startswith(route):
                opened.append(route)
        page.goto(page.crm_base + "/companies")
        settle(page, 2000)
        w.check("norole", role, "record which pages open by address (no expectation set yet)",
                ", ".join(opened) or "none", True, kind="info")
        if opened:
            w.step(page, "norole", "after", role, user,
                   f"Typed /companies as a login with no CRM role: the page opens ({', '.join(opened)} all open).",
                   pins=[pin(page.locator("body"), "No sidebar, yet these pages open by address. The data is still "
                                                   "limited by server permissions; confirm this is intended.",
                             "should")])


fw.run([("sidebar", roles), ("norole", norole)], only=set(sys.argv[2:]) or None)
fw.finish()
