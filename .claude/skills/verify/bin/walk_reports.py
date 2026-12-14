"""Walk Reports for Admin and Sales, and its absence for Estimations (features/reports.md).

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_reports.py <out dir> [function ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_walk import FeatureWalk, settle  # noqa: E402

fw = FeatureWalk("reports", "Reports", Path(sys.argv[1]))
w = fw.w
w.change("hub", "Reports page", "Home's Reports button opens the Reports page with two report cards.")
w.change("cohort", "Sales Cohort Report", "Opens /reports/sales-cohort without an error.")
w.change("flow", "Flow Report", "Opens /reports/flow without an error.")
w.change("roles", "No Reports for Estimations", "Estimations users have no Reports button on Home.")

ERROR_TEXT = ("Error loading", "Failed to load", "Something went wrong", "Not permitted")


def no_error(page) -> bool:
    body = page.locator("body").inner_text()
    return not any(e in body for e in ERROR_TEXT)


def walk_role(role: str) -> None:
    user = fw.user(role)
    with fw.session(role) as page:
        settle(page, 2000)
        w.step(page, "hub", "after", role, user, "Open Reports from Home's header.",
               click=page.get_by_role("button", name="Reports", exact=True))
        settle(page, 1500)
        cards = [c for c in ("Sales Cohort Report", "Flow Report") if page.get_by_text(c, exact=True).count()]
        w.check("hub", role, "Sales Cohort Report and Flow Report", ", ".join(cards) or "none", len(cards) == 2)
        for cid, card, path in (("cohort", "Sales Cohort Report", "/reports/sales-cohort"),
                                ("flow", "Flow Report", "/reports/flow")):
            page.goto(page.crm_base + "/reports")  # back to the hub (each report also has a back arrow)
            settle(page, 1200)
            w.step(page, cid, "after", role, user, f"Open {card}.", click=page.get_by_text(card, exact=True))
            settle(page, 3000)
            at = page.url.replace(page.crm_base, "")
            ok = at.startswith(path) and no_error(page)
            w.check(cid, role, f"{path} loads without an error", at + ("" if no_error(page) else " (error shown)"), ok)
            w.step(page, cid, "after", role, user, f"{card} as {role}.")


def admin() -> None:
    walk_role("Admin")


def sales() -> None:
    walk_role("Sales")


def estimations() -> None:
    for role in ("Estimations User", "Estimations Lead"):
        with fw.session(role) as page:
            settle(page, 2000)
            has = page.get_by_role("button", name="Reports", exact=True).count() > 0
            w.check("roles", role, "no Reports button on Home", "has it" if has else "none", not has)


fw.run([("hub", admin), ("hub", sales), ("roles", estimations)], only=set(sys.argv[2:]) or None)
fw.finish()
