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

# Logical role -> the login a walk uses. The qa logins come from qa/config; Sales uses a real sales user who owns
# data (the qa sales logins own nothing), picked with `crm_env.py users` and given the qa password on the walk site
# only with `crm_env.py set-password`.
WALK_USERS = {
    "Admin": "qa.admin@nirmaan.test",
    "Sales": "harshitha@nirmaan.app",
    "Estimations User": "qa.estuser@nirmaan.test",
    "Estimations Lead": "qa.estlead@nirmaan.test",
    "No CRM role": "qa.norole@nirmaan.test",
}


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

    def user(self, role: str) -> str:
        return WALK_USERS[role]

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
            except Exception as e:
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
