#!/usr/bin/env python3
"""Drive the CRM walk site with headless Playwright and save evidence to disk.

    drive.py login --role sales
    drive.py snap  --role admin /companies 01-companies [--wait-text "Companies"]

`--role` is a logical role key from the qa config (admin, sales, sales2, est_user, est_lead, norole); `--user` and
`--password` override it. `snap` logs in through the real login page, opens <route>, waits for the page to settle
(and for <text>, if given), then saves <name>.png, <name>.aria.txt (ARIA snapshot) and <name>.txt (URL and visible
text) under the run's evidence folder, and prints their paths.

For a flow, import it from a script (run with the venv python, see SKILL.md):

    import sys; sys.path.insert(0, ".claude/skills/verify/bin")
    from drive import session, save, sidebar
    with session("sales") as (page, out):
        sidebar(page, "Company")
        save(page, out, "01-companies")

Evidence goes to $VERIFY_OUT, else ~/claude-artifacts/verify/crm-walk/<UTC timestamp>/; cleanup never removes it.
The app is the checkout served by `crm_env.py serve` at http://localhost:8081 on site crm-walk.localhost. It never
drives the developer's own site (crm.localhost, port 8001).
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import re
import sys
from pathlib import Path

import yaml
from playwright.sync_api import Page, sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from crm_env import FRONTEND, QA_DIR, STATE, qa_password  # noqa: E402

DEV_SITE_PORT = 8001


def qa_config() -> dict:
    return yaml.safe_load((QA_DIR / "config" / "env.before.yaml").read_text())


def role_user(role: str) -> tuple[str, str]:
    """(email, password) of the seeded qa login for a logical role key."""
    cfg = qa_config()
    if role not in cfg["users"]:
        sys.exit(f"drive: unknown role {role!r}; one of {', '.join(cfg['users'])}")
    return cfg["users"][role]["email"], qa_password()


def base_url() -> str:
    if not STATE.exists():
        sys.exit("drive: nothing is served; run crm_env.py serve <checkout> --wait first")
    url = json.loads(STATE.read_text())["url"]
    if f":{DEV_SITE_PORT}" in url:
        sys.exit("drive: refusing to drive the developer's own site (port 8001)")
    return url


def evidence_dir() -> Path:
    out = os.environ.get("VERIFY_OUT")
    if not out:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = str(Path.home() / "claude-artifacts" / "verify" / "crm-walk" / stamp)
    path = Path(out)
    path.mkdir(parents=True, exist_ok=True)
    return path


def login(page: Page, base: str, email: str, password: str) -> None:
    page.goto(f"{base}/login")
    page.get_by_placeholder("you@company.com").fill(email)
    page.get_by_placeholder("Enter your password").fill(password)
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.wait_for_url(lambda url: "/login" not in url, timeout=30_000)
    page.wait_for_load_state("networkidle")


def sidebar(page: Page, label: str) -> None:
    """Click a sidebar entry (Home, My Team, Company, Contact, Projects, Tasks). They are links; scope to links so a
    dashboard tile or a page title with the same word does not match."""
    page.locator("a[href]").filter(has_text=re.compile(rf"^\s*{re.escape(label)}\s*$")).first.click()
    page.wait_for_load_state("networkidle")


def settle(page: Page, ms: int = 1200) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(ms)


def save(page: Page, out: Path, name: str) -> list[Path]:
    png, aria, txt = out / f"{name}.png", out / f"{name}.aria.txt", out / f"{name}.txt"
    page.screenshot(path=str(png), full_page=True)
    aria.write_text(page.locator("body").aria_snapshot())
    txt.write_text(f"url: {page.url}\n\n" + page.locator("body").inner_text())
    return [png, aria, txt]


@contextlib.contextmanager
def session(role: str | None = None, user: str | None = None, password: str | None = None,
            base: str | None = None, headed: bool = False, viewport: tuple[int, int] = (1440, 900)):
    """Log in as a qa role (or an explicit user) and yield (page, evidence folder). On failure saves FAIL.*"""
    if role:
        user, default_pw = role_user(role)
        password = password or default_pw
    if not (user and password):
        sys.exit("drive: give a role, or a user and password")
    base = base or base_url()
    out = evidence_dir()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed)
        page = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]},
                                   accept_downloads=True).new_page()
        page.crm_base = base  # type: ignore[attr-defined]
        try:
            login(page, base, user, password)
            yield page, out
        except Exception:
            with contextlib.suppress(Exception):
                save(page, out, "FAIL")
            raise
        finally:
            browser.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["snap", "login"])
    ap.add_argument("route", nargs="?")
    ap.add_argument("name", nargs="?")
    ap.add_argument("--role")
    ap.add_argument("--user")
    ap.add_argument("--password")
    ap.add_argument("--wait-text")
    ap.add_argument("--headed", action="store_true")
    a = ap.parse_args()
    if a.cmd == "snap" and not (a.route and a.name):
        ap.error("snap needs <route> <name>")
    with session(a.role, a.user, a.password, headed=a.headed) as (page, out):
        if a.cmd == "login":
            print(f"logged in; landed on {page.url}")
            for f in save(page, out, "login"):
                print(f)
            return
        page.goto(f"{page.crm_base}{a.route}")  # type: ignore[attr-defined]
        settle(page)
        if a.wait_text:
            page.get_by_text(a.wait_text).first.wait_for(timeout=30_000)
        for f in save(page, out, a.name):
            print(f)


if __name__ == "__main__":
    main()
