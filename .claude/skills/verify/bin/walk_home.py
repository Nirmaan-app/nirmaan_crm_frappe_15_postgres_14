"""Walk Home for each role: its tabs, Admin's four tabs, the header buttons (features/home.md).

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_home.py <out dir> [function ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, pin, settle  # noqa: E402

fw = FeatureWalk("home", "Home", Path(sys.argv[1]))
w = fw.w
w.change("tabs", "Home tabs per role", "Admin sees four review tabs, Sales one, Estimations users two.")
w.change("admin-tabs", "Admin's tabs open", "Each of Admin's four tabs opens without an error.")
w.change("header", "Header buttons per role", "Admin and Sales get Reports and Calendar; Estimations users Calendar.")

TABS = {
    "Admin": ["Sales Review", "Estimations Review", "BOQ/BCS Review", "Project Review"],
    "Sales": ["Sales Review"],
    "Estimations User": ["Estimations Review", "BOQ/BCS Review"],
    "Estimations Lead": ["Estimations Review", "BOQ/BCS Review"],
}
HEADER = {"Admin": ["Reports", "Calendar"], "Sales": ["Reports", "Calendar"],
          "Estimations User": ["Calendar"], "Estimations Lead": ["Calendar"]}
ERROR_TEXT = ("Error loading", "Failed to load", "Something went wrong")


def tabs_of(page) -> list[str]:
    return [t.strip() for t in page.get_by_role("tab").all_inner_texts() if t.strip()]


def no_error(page) -> bool:
    body = page.locator("body").inner_text()
    return not any(e in body for e in ERROR_TEXT)


def roles() -> None:
    for role, expected in TABS.items():
        user = fw.user(role)
        with fw.session(role) as page:
            settle(page, 2500)
            seen = tabs_of(page)
            w.check("tabs", role, ", ".join(expected), ", ".join(seen) or "none", seen == expected)
            buttons = [b for b in ("Reports", "Calendar") if page.get_by_role("button", name=b, exact=True).count()]
            w.check("header", role, ", ".join(HEADER[role]), ", ".join(buttons) or "none", buttons == HEADER[role])
            w.step(page, "tabs", "after", role, user, f"Home as {role}: tabs {', '.join(seen)}; header {', '.join(buttons)}.",
                   pins=[pin(page.get_by_role("tablist").first, f"{role}: {len(seen)} tab(s)", "info")] if seen else [])


def admin_tabs() -> None:
    role, user = "Admin", fw.user("Admin")
    with fw.session(role) as page:
        settle(page, 2000)
        for name in TABS["Admin"]:
            tab = page.get_by_role("tab", name=name, exact=True)
            w.step(page, "admin-tabs", "after", role, user, f"Open the {name} tab.", click=tab)
            settle(page, 2500)
            ok = no_error(page)
            w.check("admin-tabs", role, f"{name} opens without an error", "ok" if ok else "error shown", ok)
        w.step(page, "admin-tabs", "after", role, user, "Project Review: the projects table scoped to review statuses.")


fw.run([("tabs", roles), ("admin-tabs", admin_tabs)], only=set(sys.argv[2:]) or None)
fw.finish()
