#!/usr/bin/env python3
"""The CRM walk environment: a copy of the dev site's database, served from any checkout.

Nirmaan CRM runs in one Docker container (frappe) with one Postgres container. The dev site `crm.localhost` (port
8001) is the developer's own data and is never driven by a walk. This script gives walks their own site instead:

    crm_env.py create                  copy crm.localhost's database into the walk site crm-walk.localhost
    crm_env.py seed-users              create the qa.* role logins (qa/tools/seed_users.py) on the walk site
    crm_env.py serve <checkout> [--wait]
                                       serve that checkout's code against the walk site:
                                       backend on container port 8002, frontend (Vite) on http://localhost:8081
    crm_env.py status                  what is served, from which checkout and commit
    crm_env.py doctor                  read-only health check; stop on any FAIL line
    crm_env.py script <file.py> [args] run a Python file inside the container with the walk site connected,
                                       importing the served checkout's code (nothing is written without commit)
    crm_env.py users ["<role profile>"] the enabled CRM users per role profile, with the companies, projects and tasks
                                       each one sees on the walk site, to pick a user who has the walk's data
    crm_env.py set-password <email>    give a user the qa password on the walk site only (never on the dev site)
    crm_env.py stop                    stop what `serve` started
    crm_env.py destroy --yes           drop the walk site's database and folder (a delete: ask the owner first)

Only one checkout is served at a time: the container publishes 8081 as its single free port. A before/after walk
serves the "before" checkout, walks it, then serves the "after" checkout.

Layout it expects (override with CRM_WALK_ROOT): a folder holding `crm-bench/` (the bench, with `sites/` and
`apps/nirmaan_crm/crm/node_modules`), mounted into the frappe container. Checkouts to serve must live under that
folder so the container can see them. Stdlib only; runs on the host (macOS or Linux) and calls `docker`.
"""

from __future__ import annotations

import json
import os
import secrets
import shlex
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

FRAPPE = os.environ.get("CRM_FRAPPE_CONTAINER", "nirmaan-dev-frappe-1")
POSTGRES = os.environ.get("CRM_POSTGRES_CONTAINER", "nirmaan-dev-postgresql-1")
SOURCE_SITE = "crm.localhost"
WALK_SITE = "crm-walk.localhost"
BACKEND_PORT = 8002   # inside the container only
FRONTEND_PORT = 8081  # published to the host
FRONTEND = f"http://localhost:{FRONTEND_PORT}"
BACKEND_MARK = f"--site {WALK_SITE} serve --port {BACKEND_PORT}"
VITE_MARK = "/.crm-walk/vite.config.mjs"


def self_safe(mark: str) -> str:
    """A pgrep/pkill -f pattern matching `mark` but not the shell running pkill: that shell's command line holds the
    pattern text itself, so a plain pattern kills its own shell before the next command runs. "[x]rest" matches "xrest"
    while the literal "[x]rest" in the shell's command line does not."""
    return f"[{mark[0]}]{mark[1:]}"


# ── locations ────────────────────────────────────────────────────────────────


def host_root() -> Path:
    """The folder that holds crm-bench/ (and is mounted into the container)."""
    if os.environ.get("CRM_WALK_ROOT"):
        return Path(os.environ["CRM_WALK_ROOT"]).resolve()
    here = Path(__file__).resolve()
    for d in here.parents:
        if (d / "crm-bench" / "apps" / "frappe").is_dir():
            return d
    sys.exit("crm_env: no crm-bench/ found above this checkout; set CRM_WALK_ROOT")


ROOT = host_root()
BENCH = ROOT / "crm-bench"
SITES = BENCH / "sites"
WALK_DIR = ROOT / ".crm-walk"  # vite config, node_modules link, venv; outside every repo
STATE = WALK_DIR / "serve.json"
MAIN_NODE_MODULES = BENCH / "apps" / "nirmaan_crm" / "crm" / "node_modules"
REPO = Path(__file__).resolve().parents[4]
QA_DIR = Path(os.environ.get("CRM_QA_DIR", REPO / "qa"))  # this checkout's qa/


def container_root() -> str:
    mounts = json.loads(run(["docker", "inspect", FRAPPE, "--format", "{{json .Mounts}}"]).stdout)
    for m in mounts:
        if Path(m["Source"]).resolve() == ROOT:
            return m["Destination"]
    sys.exit(f"crm_env: {ROOT} is not mounted into {FRAPPE}")


def in_container(path: Path) -> str:
    path = path.resolve()
    try:
        rel = path.relative_to(ROOT)
    except ValueError:
        sys.exit(f"crm_env: {path} is not under {ROOT}, so the container cannot see it")
    return f"{container_root()}/{rel.as_posix()}"


# ── shell helpers ────────────────────────────────────────────────────────────


def run(cmd: list[str], check: bool = True, input: str | None = None) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, input=input)
    if check and r.returncode != 0:
        sys.exit(f"crm_env: command failed ({r.returncode}): {' '.join(shlex.quote(c) for c in cmd)}\n{r.stderr.strip()}")
    return r


def frappe_sh(script: str, check: bool = True, detach: bool = False, env: dict | None = None) -> subprocess.CompletedProcess:
    cmd = ["docker", "exec"] + (["-d"] if detach else [])
    for k, v in (env or {}).items():
        cmd += ["-e", f"{k}={v}"]
    return run(cmd + ["-w", f"{container_root()}/crm-bench/sites", FRAPPE, "bash", "-c", script], check=check)


def psql(sql: str, db: str = "postgres") -> str:
    return run(["docker", "exec", POSTGRES, "psql", "-U", "postgres", "-d", db, "-At", "-c", sql]).stdout.strip()


def http_ok(url: str, timeout: float = 3) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def site_config(site: str) -> dict:
    return json.loads((SITES / site / "site_config.json").read_text())


def git(checkout: Path, *args: str) -> str:
    return run(["git", "-C", str(checkout), *args]).stdout.strip()


# ── commands ─────────────────────────────────────────────────────────────────


def create(_args: list[str]) -> None:
    if (SITES / WALK_SITE).exists():
        sys.exit(f"crm_env: {WALK_SITE} already exists. `destroy --yes` it first (ask the owner) or reuse it.")
    src = site_config(SOURCE_SITE)
    db = "_walk_" + secrets.token_hex(6)
    password = secrets.token_hex(12)
    print(f"copying {SOURCE_SITE} ({src['db_name']}) into {WALK_SITE} ({db}) ...")
    psql(f"CREATE ROLE \"{db}\" LOGIN PASSWORD '{password}'")
    psql(f"CREATE DATABASE \"{db}\" OWNER \"{db}\"")
    dump = (f"pg_dump -U postgres -Fc {shlex.quote(src['db_name'])} | "
            f"pg_restore -U postgres --no-owner --role={shlex.quote(db)} -d {shlex.quote(db)}")
    r = run(["docker", "exec", POSTGRES, "bash", "-c", dump], check=False)
    if r.returncode not in (0, 1):  # pg_restore exits 1 on harmless warnings
        sys.exit(f"crm_env: copy failed: {r.stderr.strip()[-800:]}")
    site = SITES / WALK_SITE
    for sub in ("private/files", "private/backups", "public/files", "logs", "locks"):
        (site / sub).mkdir(parents=True, exist_ok=True)
    config = {**src, "db_name": db, "db_password": password,
              "mute_emails": 1, "pause_scheduler": 1, "disable_push": 1,
              "walk_copied_from": SOURCE_SITE,
              "walk_copied_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (site / "site_config.json").write_text(json.dumps(config, indent=1) + "\n")
    count = frappe_sh(f"../env/bin/python -c \"import frappe; frappe.init(site='{WALK_SITE}', sites_path='.'); "
                      "frappe.connect(); print(frappe.db.count('CRM Company'), frappe.db.count('CRM BOQ'))\"").stdout.split()
    print(f"Ready. {WALK_SITE}: {count[0]} companies, {count[1]} projects (copied {config['walk_copied_at']}).")
    print("Emails muted, scheduler paused. Next: crm_env.py seed-users, then crm_env.py serve <checkout> --wait")


def seed_users(_args: list[str]) -> None:
    config = QA_DIR / "config" / "env.before.yaml"
    seeder = QA_DIR / "tools" / "seed_users.py"
    if not seeder.exists():
        sys.exit(f"crm_env: {seeder} not found; set CRM_QA_DIR to the qa/ folder")
    r = frappe_sh(f"../env/bin/python {shlex.quote(in_container(seeder))} --site {WALK_SITE} "
                  f"--config {shlex.quote(in_container(config))}", check=False)
    print(r.stdout.strip()[-1500:] or r.stderr.strip()[-1500:])
    if r.returncode:
        sys.exit(r.returncode)


def write_vite_config(checkout: Path) -> None:
    WALK_DIR.mkdir(exist_ok=True)
    link = WALK_DIR / "node_modules"
    if not link.exists():
        link.symlink_to(os.path.relpath(MAIN_NODE_MODULES, WALK_DIR))
    root = in_container(checkout / "crm")
    (WALK_DIR / "vite.config.mjs").write_text(f"""// Written by crm_env.py serve. Dev-only: serves {checkout.name}/crm against the walk site.
import path from 'path';
import react from '@vitejs/plugin-react';
const root = {json.dumps(root)};
export default {{
  root, envDir: root, plugins: [react()],
  server: {{ host: true, port: {FRONTEND_PORT}, strictPort: true,
    proxy: {{ '^/(app|api|assets|files|private)': {{ target: 'http://127.0.0.1:{BACKEND_PORT}', ws: true, changeOrigin: true }} }} }},
  resolve: {{ alias: {{ '@': path.resolve(root, 'src') }} }},
}};
""")


def link_node_modules(checkout: Path) -> None:
    """The checkout uses the main checkout's node_modules (installed in the container) when its dependencies match."""
    crm = checkout / "crm"
    nm = crm / "node_modules"
    main_pkg = (MAIN_NODE_MODULES.parent / "package.json").read_text()
    if (crm / "package.json").read_text() != main_pkg:
        print("WARN: this checkout's crm/package.json differs from the installed one; run `yarn install` in it "
              "inside the container if the frontend fails to start")
    if not nm.exists():
        nm.symlink_to(os.path.relpath(MAIN_NODE_MODULES, crm))


def stop(_args: list[str] | None = None) -> None:
    backend, vite = shlex.quote(self_safe(BACKEND_MARK)), shlex.quote(self_safe(VITE_MARK))
    frappe_sh(f"pkill -f -- {backend}; pkill -f -- {vite}; true", check=False)
    for _ in range(20):
        if not frappe_sh(f"pgrep -f -- {backend} || pgrep -f -- {vite}", check=False).stdout.strip():
            break
        time.sleep(0.5)
    if STATE.exists():
        STATE.unlink()
    print("stopped")


def port_holder(port: int) -> str:
    """The command line of the process listening on a container port, or '' when the port is free."""
    r = frappe_sh(f"for p in /proc/[0-9]*; do ls -l $p/fd 2>/dev/null | grep -q socket || continue; "
                  f"inode=$(awk 'NR>1 && $2 ~ /:{port:04X}$/ && $4==\"0A\" {{print $10}}' /proc/net/tcp /proc/net/tcp6 | head -1); "
                  f"[ -n \"$inode\" ] || exit 0; ls -l $p/fd 2>/dev/null | grep -q \"socket:\\[$inode\\]\" && "
                  f"tr '\\0' ' ' < $p/cmdline && exit 0; done", check=False)
    return r.stdout.strip()


def serve(args: list[str]) -> None:
    if not args:
        sys.exit("usage: crm_env.py serve <checkout> [--wait]")
    if not (SITES / WALK_SITE).exists():
        sys.exit(f"crm_env: {WALK_SITE} does not exist; run crm_env.py create first")
    checkout = Path(args[0]).resolve()
    if not (checkout / "nirmaan_crm" / "hooks.py").exists():
        sys.exit(f"crm_env: {checkout} is not a nirmaan_crm checkout")
    stop()
    for port in (BACKEND_PORT, FRONTEND_PORT):
        holder = port_holder(port)
        if holder:
            sys.exit(f"crm_env: container port {port} is taken by a process serve did not start:\n  {holder}\n"
                     "Stop it (if it is yours) and run serve again.")
    link_node_modules(checkout)
    write_vite_config(checkout)
    code = in_container(checkout)
    frappe_sh(f"../env/bin/python -m frappe.utils.bench_helper frappe {BACKEND_MARK} > /tmp/crm-walk-backend.log 2>&1",
              detach=True, env={"PYTHONPATH": code})
    frappe_sh(f"cd {shlex.quote(code)}/crm && ./node_modules/.bin/vite --config {container_root()}{VITE_MARK} "
              "> /tmp/crm-walk-vite.log 2>&1", detach=True)
    state = {"checkout": str(checkout), "commit": git(checkout, "rev-parse", "--short=9", "HEAD"),
             "branch": git(checkout, "rev-parse", "--abbrev-ref", "HEAD"), "url": FRONTEND,
             "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    STATE.write_text(json.dumps(state, indent=1) + "\n")
    if "--wait" in args:
        for _ in range(90):
            if http_ok(f"{FRONTEND}/api/method/ping") and http_ok(f"{FRONTEND}/src/main.tsx"):
                break
            time.sleep(1)
        else:
            sys.exit("crm_env: not answering after 90 s; see /tmp/crm-walk-backend.log and /tmp/crm-walk-vite.log "
                     "in the container, or run crm_env.py doctor")
    print(f"serving {checkout.name} @ {state['commit']} ({state['branch']}) on {WALK_SITE}: open {FRONTEND}/")


def status(_args: list[str]) -> None:
    if not STATE.exists():
        print("nothing served")
        return
    s = json.loads(STATE.read_text())
    print(f"{s['url']}  ←  {s['checkout']} @ {s['commit']} ({s['branch']}), site {WALK_SITE}, since {s['started_at']}")


MAP_MAX_AGE_DAYS = 30


def map_freshness(features: Path, today) -> list[tuple[str, str]]:
    """(level, text) lines on how current the feature map is: level is "ok" or "WARN", never "FAIL".

    WARN when features/README.md's `Last maintained:` date is over MAP_MAX_AGE_DAYS old (or missing), and per feature
    file when its `Last walked (...)` stamp is missing, says failed, or is over MAP_MAX_AGE_DAYS old.
    """
    import datetime
    import re
    out = []
    readme = features / "README.md"
    m = re.search(r"^Last maintained: (\d{4}-\d{2}-\d{2})", readme.read_text(), re.M) if readme.exists() else None
    if not m:
        out.append(("WARN", "feature map: no `Last maintained: <date>` line in features/README.md"))
    else:
        age = (today - datetime.date.fromisoformat(m.group(1))).days
        out.append(("WARN" if age > MAP_MAX_AGE_DAYS else "ok",
                    f"feature map last maintained {m.group(1)} ({age} days ago)"
                    + (": re-check every feature file against the code and the live app, then move the date"
                       if age > MAP_MAX_AGE_DAYS else "")))
    for md in sorted(features.glob("*.md")):
        if md.name == "README.md":
            continue
        stamps = re.findall(r"^Last walked \((\S+)\): (\d{4}-\d{2}-\d{2}) UTC at (\w+), (passed|failed)\.$",
                            md.read_text(), re.M)
        if not stamps:
            out.append(("WARN", f"{md.name}: never walked (no Last walked stamp)"))
            continue
        for script, day, commit, result in stamps:
            age = (today - datetime.date.fromisoformat(day)).days
            if result == "failed":
                out.append(("WARN", f"{md.name}: last walk failed ({script} on {day} at {commit})"))
            elif age > MAP_MAX_AGE_DAYS:
                out.append(("WARN", f"{md.name}: last walked {age} days ago ({script} on {day}); walk it again"))
    return out


def doctor(_args: list[str]) -> None:
    """Read-only. Every line is ok, WARN or FAIL."""
    fails = 0

    def line(ok: bool, text: str, warn: bool = False) -> None:
        nonlocal fails
        tag = "ok  " if ok else ("WARN" if warn else "FAIL")
        fails += 0 if ok or warn else 1
        print(f"{tag} {text}")

    line(run(["docker", "inspect", "-f", "{{.State.Running}}", FRAPPE], check=False).stdout.strip() == "true",
         f"container {FRAPPE} is running")
    line((SITES / WALK_SITE / "site_config.json").exists(), f"walk site {WALK_SITE} exists")
    if (SITES / WALK_SITE / "site_config.json").exists():
        cfg = site_config(WALK_SITE)
        line(cfg["db_name"] != site_config(SOURCE_SITE)["db_name"], "walk site has its own database (not the dev site's)")
        line(bool(cfg.get("mute_emails")) and bool(cfg.get("pause_scheduler")), "emails muted and scheduler paused")
        print(f"     copied from {cfg.get('walk_copied_from')} at {cfg.get('walk_copied_at')}")
    line(STATE.exists(), "a checkout is served (crm_env.py serve <checkout>)")
    if STATE.exists():
        s = json.loads(STATE.read_text())
        checkout = Path(s["checkout"])
        head = git(checkout, "rev-parse", "--short=9", "HEAD") if checkout.exists() else "missing"
        line(head == s["commit"], f"served code is {checkout.name} @ {s['commit']}", warn=True)
        if head != s["commit"]:
            print(f"     the checkout moved to {head} since serve; Python changes need `serve` again")
        pid = frappe_sh(f"pgrep -f -- {shlex.quote(self_safe(BACKEND_MARK))} | head -1", check=False).stdout.strip()
        envv = frappe_sh(f"tr '\\0' '\\n' < /proc/{pid}/environ | grep ^PYTHONPATH=", check=False).stdout.strip() if pid else ""
        line(bool(pid) and envv.endswith(in_container(checkout)), "backend process imports the served checkout")
        holder = port_holder(FRONTEND_PORT)
        line(VITE_MARK in holder, f"port {FRONTEND_PORT} is held by the frontend serve started"
             + ("" if VITE_MARK in holder else f" (held by: {holder[:120] or 'nothing'})"))
        line(http_ok(f"{FRONTEND}/api/method/ping"), f"backend answers through {FRONTEND}")
        line(http_ok(f"{FRONTEND}/src/main.tsx"), "frontend (Vite) serves the checkout's source")
    line((QA_DIR / "config" / "env.before.yaml").exists(), f"qa role logins config at {QA_DIR}/config")
    has_pw = bool(os.environ.get("QA_PASSWORD")) or ((QA_DIR / ".env").exists() and "QA_PASSWORD=" in (QA_DIR / ".env").read_text())
    line(has_pw, "qa password available ($QA_PASSWORD or qa/.env)")
    vpy = WALK_DIR / "venv" / "bin" / "python"
    line(vpy.exists() and run([str(vpy), "-c", "import playwright, yaml"], check=False).returncode == 0,
         f"host Playwright venv at {WALK_DIR}/venv (python -m venv; pip install playwright==1.60.0 pyyaml pillow)")
    import datetime
    features = Path(__file__).resolve().parents[1] / "features"
    for level, text in map_freshness(features, datetime.datetime.now(datetime.timezone.utc).date()):
        line(level == "ok", text, warn=True)
    if STATE.exists():
        print(f"     URL: {FRONTEND}/")
    sys.exit(1 if fails else 0)


def script(args: list[str]) -> None:
    if not args:
        sys.exit("usage: crm_env.py script <file.py> [args]")
    if not STATE.exists():
        sys.exit("crm_env: nothing served; `serve <checkout>` first so the script imports that checkout's code")
    checkout = Path(json.loads(STATE.read_text())["checkout"])
    runner = Path(__file__).resolve().parent / "run_in_site.py"
    target = Path(args[0]).resolve()
    if ROOT not in target.parents:  # e.g. a db script saved with the evidence: copy it where the container sees it
        staged = WALK_DIR / "scripts" / f"{int(time.time() * 1000)}-{target.name}"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_text(target.read_text())
        target = staged
    argv = " ".join(shlex.quote(a) for a in args[1:])
    r = frappe_sh(f"../env/bin/python {shlex.quote(in_container(runner))} {WALK_SITE} "
                  f"{shlex.quote(in_container(target))} {argv}", check=False, env={"PYTHONPATH": in_container(checkout)})
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    sys.exit(r.returncode)


USERS_PY = '''
import json, sys, frappe
profiles = sys.argv[1:] or ["Nirmaan Admin User Profile", "Nirmaan Sales User Profile",
                            "Nirmaan Estimations User Profile", "Nirmaan Estimations Lead Profile"]
for profile in profiles:
    rows = []
    for u in frappe.get_all("CRM Users", filters={"nirmaan_role_name": profile}, pluck="name"):
        if not frappe.db.get_value("User", u, "enabled"):
            continue
        frappe.set_user(u)
        rows.append((u, len(frappe.get_list("CRM Company", filters={"assigned_sales": u}, pluck="name", limit=0)),
                     len(frappe.get_list("CRM BOQ", pluck="name", limit=0)),
                     len(frappe.get_list("CRM Task", pluck="name", limit=0))))
        frappe.set_user("Administrator")
    print(profile)
    for u, c, p, t in sorted(rows, key=lambda r: (-r[1], -r[2], r[0])):
        print(f"  {u:<40} own companies {c:>4}   projects seen {p:>5}   tasks seen {t:>5}")
'''


def users(args: list[str]) -> None:
    tmp = WALK_DIR / "users_query.py"
    WALK_DIR.mkdir(exist_ok=True)
    tmp.write_text(USERS_PY)
    script([str(tmp), *args])


def qa_password() -> str:
    """The shared qa password, never committed: $QA_PASSWORD, else QA_PASSWORD=<pw> in qa/.env (git-ignored)."""
    if os.environ.get("QA_PASSWORD"):
        return os.environ["QA_PASSWORD"]
    env_file = QA_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.strip().startswith("QA_PASSWORD="):
                return line.split("=", 1)[1].strip().strip("'\"")
    sys.exit(f"crm_env: no qa password: set QA_PASSWORD or add QA_PASSWORD=<pw> to {env_file}")


def set_password(args: list[str]) -> None:
    """Walk site only: the database name is checked to be a walk copy before anything is written."""
    if len(args) != 1:
        sys.exit("usage: crm_env.py set-password <email>")
    if not site_config(WALK_SITE)["db_name"].startswith("_walk_"):
        sys.exit("crm_env: refusing: the walk site's database is not a walk copy")
    code = (f"import frappe; from frappe.utils.password import update_password; "
            f"frappe.init(site='{WALK_SITE}', sites_path='.'); frappe.connect(); "
            f"assert frappe.conf.db_name.startswith('_walk_'); "
            f"assert frappe.db.exists('User', {args[0]!r}), 'no such user'; "
            f"update_password({args[0]!r}, {qa_password()!r}); frappe.db.commit(); print('password set on', frappe.local.site)")
    r = frappe_sh(f"../env/bin/python -c {shlex.quote(code)}", check=False)
    print((r.stdout or r.stderr).strip().splitlines()[-1])
    sys.exit(r.returncode)


def destroy(args: list[str]) -> None:
    if "--yes" not in args:
        sys.exit("crm_env: destroy drops the walk site's database. Ask the owner, then run `destroy --yes`.")
    site = SITES / WALK_SITE
    if not site.exists():
        sys.exit(f"crm_env: {WALK_SITE} does not exist")
    db = site_config(WALK_SITE)["db_name"]
    if not db.startswith("_walk_"):
        sys.exit(f"crm_env: refusing: {WALK_SITE}'s database {db!r} is not a walk copy")
    stop()
    psql(f"DROP DATABASE IF EXISTS \"{db}\"")
    psql(f"DROP ROLE IF EXISTS \"{db}\"")
    run(["rm", "-rf", str(site)])
    print(f"destroyed {WALK_SITE} ({db})")


COMMANDS = {"create": create, "seed-users": seed_users, "serve": serve, "status": status, "doctor": doctor,
            "script": script, "users": users, "set-password": set_password, "stop": stop, "destroy": destroy}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    COMMANDS[sys.argv[1]](sys.argv[2:])
