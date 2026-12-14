---
name: verify
description: Drive the Nirmaan CRM web app (React SPA over the Frappe backend) as a real role user on a copy of the dev database, and save screenshot, ARIA and DB evidence. Use to prove a change works on screen, to walk a ticket's acceptance criteria, to record how a feature behaves for each role, or before saying a UI change is done.
---

# Verify Nirmaan CRM in the browser

The surface is the web SPA. Every user acts through it under a **CRM role profile** (Admin, Sales, Estimations
User, Estimations Lead), and the sidebar, Home tabs, pages and data change by role. The backend's whitelisted APIs
are a second surface; drive them only when a story has no screen.

`ENV` = `.claude/skills/verify/bin/crm_env.py`, `BIN` = `.claude/skills/verify/bin`, `PY` = the walk venv's Python
(`<root>/.crm-walk/venv/bin/python`, where `<root>` is the folder holding `crm-bench/`). Run every command from the
checkout's root. Host setup, once: `python3 -m venv <root>/.crm-walk/venv` and
`<root>/.crm-walk/venv/bin/pip install playwright==1.60.0 pyyaml pillow` (1.60.0 drives the Chromium build that
Playwright caches; run `PY -m playwright install chromium` if none is cached).

**Never drive `crm.localhost` (port 8001).** That is the developer's own site and database. Walks run on the walk
site `crm-walk.localhost`, a copy made by `ENV create`, served at `http://localhost:8081`. `drive.py` refuses port 8001.

## Launch

1. `python3 ENV create` once (about 30 s): copies `crm.localhost`'s database into `crm-walk.localhost`, with emails
   muted and the scheduler paused. It prints the companies and projects it copied.
2. `python3 ENV seed-users`: the qa role logins (`qa.admin@`, `qa.sales@`, `qa.estuser@`, `qa.estlead@`,
   `qa.norole@` …`nirmaan.test`) from this checkout's `qa/config/env.before.yaml`, via `qa/tools/seed_users.py`.
   Their shared password is never committed: export `QA_PASSWORD`, or put `QA_PASSWORD=<pw>` in `qa/.env`
   (git-ignored). Ask the team for it.
3. `python3 ENV serve <checkout> --wait`: serves that checkout's code against the walk site (backend on container
   port 8002, Vite on 8081). One checkout at a time: 8081 is the container's only free published port.
4. Users: feature walks pick each role's user at run time (see `features/README.md`, "Roles and the users walks
   use") and set its password on the walk site only. For a hand-written drive, `python3 ENV users ["<role
   profile>"]` lists each profile's enabled users with the companies, projects and tasks each one sees, and
   `python3 ENV set-password <email>` gives one the qa password on the walk site only.
5. After a Python change in the served checkout: `python3 ENV serve <checkout> --wait` again. Vite reloads the
   frontend by itself.

## Doctor

`python3 ENV doctor` is read-only. It checks that the walk site exists with its own database, that the served code
is the checkout and the backend imports it, that port 8081 is held by the frontend `serve` started, that the app
answers, and that the qa password is available. Run it first, and again whenever a page looks wrong. Stop on any
`FAIL` line.

It also warns (never fails) when the feature map is stale: `features/README.md`'s `Last maintained:` date over 30
days old, or a feature file whose last walk failed, is missing, or is over 30 days old. Then re-check every feature
file against the code and the live app (re-run its walk, fix what changed), and move the `Last maintained:` date.

## Drive

`BIN/drive.py` logs in through the real login page (headless Playwright on the host):

```bash
PY BIN/drive.py login --role sales
PY BIN/drive.py snap --role admin /companies 01-companies --wait-text "Companies"
```

For a flow, write a script that imports `session`, `save` and `sidebar`:

```python
import sys; sys.path.insert(0, ".claude/skills/verify/bin")
from drive import session, save, sidebar
with session("admin") as (page, out):            # a qa role key, or session(user=..., password=...)
    sidebar(page, "Company")
    save(page, out, "01-companies")
```

Handles that hold in this app:
- The sidebar entries are links: Home `/`, My Team `/team`, Company `/companies`, Contact `/contacts`, Projects
  `/boqs`, Tasks `/tasks`. Use `sidebar(page, "<label>")`.
- A table's count is the dark bubble before its `h2` title; `feature_walk.wait_badge(page, "Projects")` waits for it.
  The Companies table body is virtualized: count with the bubble, not DOM rows.
- Column filters open from a funnel icon that is a `div` with `aria-haspopup="dialog"`, not a `button`; options are
  `role=option`.
- The role is read from `localStorage` after the CRM Users record loads; reload once after login before judging a
  role-dependent layout (Companies).

To read the walk site's DB, write a Python file and run `python3 ENV script <file.py> [args]`; `frappe` is connected
as Administrator and imports the served checkout's code. Only an explicit `frappe.db.commit()` writes, and it writes
to the walk copy alone.

## Evidence

`save(page, out, name)` writes `<name>.png` (full page), `<name>.aria.txt` and `<name>.txt` (URL and visible text)
under `$VERIFY_OUT`, else `~/claude-artifacts/verify/crm-walk/<UTC time>/`. A failed session also saves `FAIL.*`.
Evidence is never removed by cleanup.

A proof is good when:
- It goes the way the user goes (sidebar, buttons, links) as the story's role, never as Administrator. Typing an
  address is setup, or the proof of a redirect.
- It shows the action and the state after it, not only the last screen.
- A write is confirmed twice: on screen, and by a DB read (`ENV script`) saved beside the screenshots.
- A number on screen matches the DB for that user (`frappe.set_user(<email>)` then `frappe.get_list(...)`).
- A step you could not drive is reported as *not walked*, with the reason. Never mark it seen through another path.

## Feature walks

`BIN/walk_<feature>.py <out dir> [function ...]` walks one feature for every role it concerns, picks each role's user
at run time, reads its expected numbers from the walk site at the start, and stamps its feature file
`Last walked (<script>): <date> UTC at <commit>, passed.` (or `failed.`) when every function ran. They share
`BIN/feature_walk.py`. Run them with `PY`, after `serve`.

## Tests

No browser, Docker or DB needed: `cd BIN && PY -m unittest test_feature_walk test_crm_env` (user picking, the
password lookup, the destroy / set-password / dev-site guards, the map freshness check) and
`cd .claude/skills/pr-walk/bin && PY -m unittest test_pr_walk test_record_finish` (the page builder, the recorder's
boxes and stamps, and that the three copied tools still equal Nirmaan Stack's when its checkout is on the machine).
Run them after changing any file in `BIN` or the pr-walk tools.

## PR walk page

A review page for one PR, built from walks driven with this skill: see the `pr-walk` skill
(`.claude/skills/pr-walk/SKILL.md`). Once the PR merges, its walk graduates into the feature walks here.

## Cleanup

- `python3 ENV stop` stops what `serve` started. Never kill processes by name.
- `python3 ENV destroy --yes` drops the walk site's database and folder. It is a delete: ask the owner first. The
  qa passwords and seeded users go with it.
- Evidence under `~/claude-artifacts/verify/` is never removed.

## Gotchas

- **One served checkout at a time.** A before/after comparison serves the "before" checkout, walks it, then serves
  the "after" one. `serve` refuses when another process holds 8081 or 8002.
- **The walk copy is from the date `create` printed** (`doctor` repeats it). Data newer than that is not there;
  `destroy --yes` then `create` refreshes it, with the owner's go-ahead.
- **No realtime.** Socket.IO is not proxied for the walk frontend; reload a screen that waits for a live update.
- **A login with no CRM role** gets no sidebar but can still open several pages by address (recorded in
  `features/login-and-roles.md`).
- The qa password comes from `$QA_PASSWORD` or `qa/.env`; `doctor` fails without it. `CRM_QA_DIR` points at another
  `qa/` folder if needed.

## Feature map

[`features/README.md`](features/README.md) lists the features, the users walks use per role, and how to drive each.
Read it before a walk. When a change alters how a mapped feature is reached or what proves it works, update its
feature file in the same commit; when a walk finds the map wrong, fix the map or say so in the report.
