---
name: pr-walk
description: Build a PR walk page for Nirmaan CRM: one self-contained HTML page that shows every change a pull request claims, screen by screen, for each role, before and after, with the clicked control boxed and problems pinned where they show. Use for /pr-walk <PR number or URL>, "walk this PR", or before reviewing a PR that changes screens.
---

# PR walk page for Nirmaan CRM

A reviewer reads a PR by its screens. This skill turns one PR into `~/claude-artifacts/crm-pr-<n>-walk.html`: a
single file that opens on a phone, with the evidence behind it in `~/claude-artifacts/verify/crm-pr-<n>/walk/`.

`BIN` below means `.claude/skills/pr-walk/bin`; `ENV`, `PY` and the walk site are as in the `verify` skill
(`.claude/skills/verify/SKILL.md`). Read that skill first.

- `BIN/record.py` turns a Playwright walk into `walk.json` plus one screenshot per step. Its docstring holds the
  data shape. `w.step(page, change, side, role, user, caption, click=<locator>, pins=[pin(<locator>, text, kind)])`
  shoots the screen with the control it clicks next boxed, then clicks it; it stops the walk when that control is not
  found, so no step is saved as clicked without its box. It scrolls once, to that control (or the first pin), and
  measures every box on that one screen, so a pin off that screen needs its own step. `w.check(change, role, expect,
  seen, ok, kind)` records a role or number check. `w.status(change, "not_walked", reason)` marks a claim it could
  not drive.
- `BIN/build_page.py <walk dir> <out.html> [--terms terms.json]` builds the page. It refuses a click or pin box
  without `w` and `h` above 0, or a step that clicked with no click box, and names the step.
- `BIN/sheet.py <walk dir> <out.jpg>` tiles every screenshot with its boxes drawn, to check each box by eye.
- The verify skill's `bin/walk_<feature>.py` files are worked examples of steps, checks and DB reads on this app.

These three files are copied unchanged from Nirmaan Stack's pr-walk skill; keep them in step with it.

## 1. Read the PR

`gh pr view <n> --repo Nirmaan-app/nirmaan_crm_frappe_15_postgres_14 --json title,body,files,headRefOid,baseRefName`.
Read the whole description. Every claim it makes becomes one `w.change(id, title, claim)`, and every number or rule
it states becomes a `w.check`. A claim with no screen (a backend change, a performance claim) is still listed; walk
its visible effect or mark it not walked with the reason.

If the description is empty or states no behaviour, derive the claims from the diff and the commits, and start each
claim's text with `Inferred from the code:` so the page shows they are not the author's.

## 2. Two checkouts: after and before

The PR's head is *after*; the merge base with its target branch is *before*. Both run on the same walk site, one at a
time (the container has one free port).

```bash
git fetch upstream pull/<n>/head:refs/remotes/upstream/pr-<n> <base branch>
git merge-base upstream/pr-<n> upstream/<base branch>                 # the base commit
git worktree add --detach <root>/crm-pr-<n> upstream/pr-<n>
git worktree add --detach <root>/crm-pr-<n>-base <base commit>
python3 ENV serve <root>/crm-pr-<n>-base --wait                       # walk every "before" step
python3 ENV serve <root>/crm-pr-<n> --wait                            # then every "after" step
```

The checkouts must live under `<root>` (the folder holding `crm-bench/`) so the container sees them. A PR that adds
fields or patches needs the walk site migrated with its code; say so and stop if that is not set up.

## 3. One user per role

Use the users in `features/README.md` (verify skill): the qa logins for Admin and the Estimations roles, and a real
sales user who owns data for Sales (`python3 ENV users`; `python3 ENV set-password <email>`, walk site only). Before
walking, prove each user sees the records the walk uses: an `ENV script` that calls `frappe.set_user(<email>)` then
`frappe.get_list(<doctype>, ...)` and prints the count. A user limited to part of the data gets empty lists, which
look like a bug in the PR.

## 4. Log in and drive

```python
import sys; sys.path.insert(0, ".claude/skills/verify/bin"); sys.path.insert(0, ".claude/skills/pr-walk/bin")
from drive import session, sidebar
from record import Walk, pin
with session(user="<email>", password="<qa password>") as (page, out):
    sidebar(page, "Projects")
```

Probe each screen first with a short script that saves screenshots, and look at them, so the walk's locators work.
Reach screens the way the role does (sidebar, buttons, links); typing an address is setup, not proof.

## 5. Read the facts from the data

Read every expected number at the start of the run, from the walk site, as each role's user (`ENV script`), and save
each script and its output under the walk's `db/` folder. A walk that writes needs fresh records on each rerun: pick
them with a query for records still in the starting state, never from a fixed list.

## 6. Write and run the walk

Write `BIN/walk_pr_<n>.py` (and `BIN/terms_pr_<n>.json`, the glossary the page shows). Rules:

- A failed role or behaviour check is kind `must` and fails its change. A number off by rounding is a `nit`.
- Pin what you see that is wrong, odd, or contradicts the PR: `must`, `should`, `nit` or `info`, with evidence `seen`
  or `guess`.
- Never mark a claim seen through another path than the user's.

Run it with `PY` into `~/claude-artifacts/verify/crm-pr-<n>/walk/`. A rerun goes into a new folder (`walk2`, ...);
never delete a run.

## 7. Build and check the page

```bash
PY BIN/build_page.py ~/claude-artifacts/verify/crm-pr-<n>/walk ~/claude-artifacts/crm-pr-<n>-walk.html --terms BIN/terms_pr_<n>.json
PY BIN/sheet.py ~/claude-artifacts/verify/crm-pr-<n>/walk ~/claude-artifacts/crm-pr-<n>-sheet.jpg
```

Before handing it over:
- Load the page at 390 px and 1280 px wide: no console errors, no sideways scroll.
- Look at the sheet: every blue click box and numbered pin sits on the control its caption names, and no red X (a
  box with no size) shows.
- Look at every screenshot that carries a pin, and at least one per change.

## 8. Clean up

`python3 ENV stop`, then `git worktree remove` the two checkouts. Leave the walk site; `ENV destroy --yes` is a
delete and waits for the owner's yes. Evidence and the page stay.

## 9. After the PR merges: graduate the walk

A PR walk runs once. Once the PR merges, each claimed change it walked becomes a feature walk anyone can rerun, or
gets a written reason it has none.

- Per feature the PR touched, add to or write the verify skill's `bin/walk_<feature>.py` from the walk's *after*
  steps. It reads its numbers from the walk site and never names a fixed record.
- Update the feature file in `.claude/skills/verify/features/` (its contract is in that folder's `README.md`).
- In `.claude/skills/verify/features/graduated.json`, give every claim id of `walk_pr_<n>.py` an entry:
  `{"<n>": {"<claim id>": "walk_<feature>.py"}}`, or `"skip: <reason>"` for a claim with nothing to walk again.
- Run each feature walk until it passes, and commit the stamp it writes with the walk.

CRM has no merge gate for this yet (Stack refuses the merge in a git hook and CI); do it as part of merging.

## Gotchas

- Port 8081 serves one checkout at a time; `ENV doctor` names any other process holding it.
- The walk site is a copy from the date `ENV doctor` prints; a PR's screens show that day's data.
- The BCS Status filter has no `Pending` option; pick another status when a walk filters by it.
- A Sales user's first visit to Companies can show the older list layout; reload once after login.
