"""What the CRM feature walks share: DB reads on the walk site, a role's user, the ways into a screen, and finish.

    .crm-walk/venv/bin/python .claude/skills/verify/bin/walk_<feature>.py <out dir> [function ...]   # checkout root

A walk builds a `FeatureWalk`, reads its expected numbers with `fw.db(...)` at the start (from the walk site, never
hard-coded), logs in with `fw.session(role)`, records screens with `fw.w.step(...)` and checks with `fw.w.check(...)`,
runs its functions with `fw.run(plan)`, and ends with `fw.finish()`. `finish` stamps the feature file with
`Last walked (<script>): <date> UTC at <commit>, passed.` only when every function ran and nothing failed.
Each `db` script and its output are saved under `<out dir>/db/`.
"""

from __future__ import annotations

import contextlib
import json
import re
import subprocess
import sys
import traceback
from pathlib import Path
from typing import Callable

BIN = Path(__file__).resolve().parent
sys.path.insert(0, str(BIN))
sys.path.insert(0, str(BIN.parents[1] / "pr-walk" / "bin"))
from crm_env import STATE  # noqa: E402
from drive import role_user, session, settle, sidebar  # noqa: E402,F401
from record import Walk, pin  # noqa: E402,F401

FEATURES = BIN.parent / "features"
CRM_ENV = BIN / "crm_env.py"

# Logical role -> CRM role profile. "No CRM role" is a login with no CRM Users record.
PROFILES = {
    "Admin": "Nirmaan Admin User Profile",
    "Sales": "Nirmaan Sales User Profile",
    "Estimations User": "Nirmaan Estimations User Profile",
    "Estimations Lead": "Nirmaan Estimations Lead Profile",
}
NO_ROLE = "No CRM role"
SEEDED_DOMAIN = "@nirmaan.test"  # the qa logins crm_env.py seed-users creates, with the qa password already set

# Run on the walk site: every enabled user per profile with the data they see, as that user (permissions applied).
CANDIDATES_DB = """
import json, frappe
profiles = %r
out = {}
for role, profile in profiles.items():
    rows = []
    for u in frappe.get_all("CRM Users", filters={"nirmaan_role_name": profile}, pluck="name"):
        if u in ("Administrator", "Guest") or not frappe.db.get_value("User", u, "enabled"):
            continue
        frappe.set_user(u)
        rows.append({"user": u,
                     "own_companies": len(frappe.get_list("CRM Company", filters={"assigned_sales": u}, pluck="name", limit=0)),
                     "projects": len(frappe.get_list("CRM BOQ", pluck="name", limit=0)),
                     "tasks": len(frappe.get_list("CRM Task", pluck="name", limit=0))})
        frappe.set_user("Administrator")
    out[role] = rows
# A login with no CRM role: its CRM Users record has no role, and its Frappe user has no role profile (so not a
# sales login whose CRM role field is merely empty, like qa.blankrole).
out["No CRM role"] = [{"user": u, "own_companies": 0, "projects": 0, "tasks": 0}
                      for u in frappe.get_all("CRM Users", filters=[["nirmaan_role_name", "is", "not set"]], pluck="name")
                      if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")
                      and not frappe.db.get_value("User", u, "role_profile_name")]
print(json.dumps(out))
"""


def pick_user(role: str, rows: list[dict], override: str | None = None) -> str:
    """The user a walk drives for `role`, from that role's candidates (see CANDIDATES_DB), by fixed rules:

    - an override (env CRM_WALK_USER_<ROLE>) wins, but must be a candidate;
    - Sales: a sales user who owns companies and sees projects, the one with the most companies (then projects),
      so "sees only their own" is proven on real data (the seeded qa sales logins own nothing);
    - every other role: the seeded qa login if there is one (its password is already set), else the first by name.
    Raises SystemExit naming the role when no candidate fits.
    """
    names = [r["user"] for r in rows]
    if override:
        if override not in names:
            raise SystemExit(f"feature walk: {override} is not an enabled {role} user on the walk site")
        return override
    if role == "Sales":
        with_data = [r for r in rows if r["own_companies"] > 0 and r["projects"] > 0]
        if not with_data:
            raise SystemExit("feature walk: no Sales user owns companies and sees projects on the walk site")
        return sorted(with_data, key=lambda r: (-r["own_companies"], -r["projects"], r["user"]))[0]["user"]
    if not rows:
        raise SystemExit(f"feature walk: no enabled {role} user on the walk site (run crm_env.py seed-users)")
    seeded = sorted(n for n in names if n.endswith(SEEDED_DOMAIN))
    return seeded[0] if seeded else sorted(names)[0]


def override_for(role: str) -> str | None:
    import os
    return os.environ.get("CRM_WALK_USER_" + re.sub(r"\W+", "_", role).upper()) or None


def served() -> dict:
    if not STATE.exists():
        sys.exit("feature walk: nothing served; run crm_env.py serve <checkout> --wait first")
    return json.loads(STATE.read_text())


class FeatureWalk:
    def __init__(self, feature: str, title: str, out: Path):
        self.feature_md = FEATURES / f"{feature}.md"
        self.out = out
        (out / "db").mkdir(parents=True, exist_ok=True)
        s = served()
        self.w = Walk(out, pr={"number": 0, "title": title, "url": "", "author": "", "head": s["commit"], "base": ""},
                      envs={"after": f"crm-walk.localhost ({Path(s['checkout']).name} @ {s['commit']})", "before": ""},
                      data_note="a copy of the developer's crm.localhost database (crm_env.py create)")
        self.password = role_user("admin")[1]
        self.ran_all = True
        self._users: dict[str, str] = {}
        self._candidates: dict | None = None

    def user(self, role: str) -> str:
        """Pick the role's user on the walk site at run time (pick_user), once per run, and give a non-seeded pick
        the qa password on the walk site only (crm_env.py set-password)."""
        if role not in self._users:
            if self._candidates is None:
                self._candidates = self.db("candidates", CANDIDATES_DB % ({**PROFILES},))
            user = pick_user(role, self._candidates.get(role, []), override_for(role))
            if not user.endswith(SEEDED_DOMAIN):
                r = subprocess.run([sys.executable, str(CRM_ENV), "set-password", user], capture_output=True, text=True)
                if r.returncode:
                    raise RuntimeError(f"set-password {user} failed: {(r.stdout + r.stderr).strip()[-300:]}")
            (self.out / "db" / "users.txt").open("a").write(f"{role}: {user}\n")
            self._users[role] = user
        return self._users[role]

    @contextlib.contextmanager
    def session(self, role: str):
        with session(user=self.user(role), password=self.password) as (page, out):
            yield page

    def db(self, name: str, code: str, *args: str) -> dict:
        """Run `code` on the walk site (crm_env.py script). It must print one JSON object as its last line."""
        path = self.out / "db" / f"{name}.py"
        path.write_text(code)
        r = subprocess.run([sys.executable, str(CRM_ENV), "script", str(path), *args], capture_output=True, text=True)
        (self.out / "db" / f"{name}.out.txt").write_text(r.stdout + r.stderr)
        if r.returncode:
            raise RuntimeError(f"db {name} failed: {r.stderr.strip()[-400:]}")
        return json.loads(r.stdout.strip().splitlines()[-1])

    def run(self, plan: list[tuple[str, Callable[[], None]]], only: set[str] | None = None) -> None:
        for cid, fn in plan:
            if only and fn.__name__ not in only:
                self.ran_all = False
                continue
            steps, checks = len(self.w.data["steps"]), len(self.w.data["checks"])
            try:
                fn()
            except (Exception, SystemExit) as e:  # SystemExit: no user fits the role (pick_user)
                traceback.print_exc()
                del self.w.data["steps"][steps:], self.w.data["checks"][checks:]
                self.w.status(cid, "failed", f"walk stopped: {type(e).__name__}: {str(e).splitlines()[0][:160]}")

    def finish(self) -> None:
        self.w.finish(self.feature_md, stamp=self.ran_all)


# ── handles that hold in this app ────────────────────────────────────────────


def count_badge(page, title: str) -> int | None:
    """The dark count bubble next to a table's title (DataTable header)."""
    h2 = page.locator("h2").filter(has_text=re.compile(rf"^\s*{re.escape(title)}")).first
    if not h2.count():
        return None
    text = h2.locator("xpath=..").locator("span").first.inner_text().strip()
    return int(text) if text.isdigit() else None


def wait_badge(page, title: str, timeout_ms: int = 20000) -> int | None:
    """Wait until the table has loaded (badge shows a number, not '—') and return it."""
    for _ in range(timeout_ms // 250):
        n = count_badge(page, title)
        if n is not None:
            return n
        page.wait_for_timeout(250)
    return None


def has_sidebar(page, label: str) -> bool:
    return page.locator("a[href]").filter(has_text=re.compile(rf"^\s*{re.escape(label)}\s*$")).count() > 0


def sidebar_link(page, label: str):
    return page.locator("a[href]").filter(has_text=re.compile(rf"^\s*{re.escape(label)}\s*$")).first


def csv_rows(path: Path) -> int:
    import csv
    with path.open(newline="", encoding="utf-8-sig") as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)
