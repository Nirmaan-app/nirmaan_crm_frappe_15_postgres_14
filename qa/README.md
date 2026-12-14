# Nirmaan CRM — before/after regression suite

> **TODO: delete this `qa/` folder after the Stack merge.**
> It exists only to compare the CRM before and after the merge into Stack.
> 1. After the merge, run the after-merge comparison (see "Run it", step 3) and fix anything BROKEN.
> 2. Wait **1 week** after the merged CRM goes live.
> 3. If no one has reported a problem with the merged CRM in that week, delete `qa/`.
>    Delete with it: the QA test logins and records (`tools/seed_users.py --teardown`), and `skills-lock.json` /
>    `.agents/skills/webapp-testing` if nothing else uses them.

Tests the CRM as it works today (baseline), so the same tests can be re-run after the CRM is merged
into Stack (plan: "Moving Nirmaan CRM into Stack: Phases") to see which flows broke.

Three layers, all driven from one catalogue of YAML cases:

| Layer | What it proves | How |
|---|---|---|
| Role access (UI) | which screens, menus, tabs, buttons each role gets | Playwright, real logins per role |
| Role access (API) | what the server lets each role read/write, even without the UI | REST calls as each role |
| Features | a user can do the job end to end (create company/contact/project/task, update status, estimations, remarks, packages, search, reports) | Playwright fills the real forms, then the API reads back what was saved |
| Flow rules | per record state: which buttons/actions exist, what each status dialog offers, which fields appear or become required, every refusal and its exact message, follow-on dialogs (reschedule, cascade, BCS off) | `ui_form` cases: set a state, open, act, observe |
| State machines | project status derived from every combination of estimation rows, locks, value roll-up, which statuses need a value, what the server accepts | table-driven API flows |
| Integration | what the server does automatically (status roll-up, values, ownership, cascades, meeting dates, user/role sync, renames) | multi-step API flows |
| End-to-end journeys | 14 journeys across features and people (sales loop, reschedule, reassignment, estimation tasks, project → Won, team onboarding + role change and what follows, sign in / log out, package routing, BCS + margin, Unknown contact, Home ↔ Tasks, revision cycle, rename + search, deal counters). Each step is checked on the server; the first broken step stops the journey, is named in `stopped_at`, and screenshots go to `results/e2e_screens/`. Design and findings: `E2E_JOURNEYS.md` | `cases/08_end_to_end.yaml`, `ui_e2e_*` in `crmqa/flows_ui.py` |
| Data snapshot | every real user still sees the same records after migration | `tools/access_snapshot.py` inside the container |

User stories (`stories/user_stories.yaml`) link to the cases; `tools/story_fit.py` says whether each
story fits the behaviour seen in a run.
`tools/feature_map.py` draws the links as one HTML page (`feature_map.html` next to the results file):
click a feature, story or case to see everything linked to it, a story × feature matrix, and a
"Needs attention" list (broken stories, open gaps, acceptance text naming an unlinked case, cases with no story).

## Layout

```
qa/
  cases/              01_login 02_role_access 03_api_access 04_features 05_integration
                      06_state_machine 07_flow_rules 08_end_to_end  (YAML)
  stories/            user_stories.yaml
  config/             env.before.yaml (old CRM site), env.after.yaml (merged site - fill TODOs)
  crmqa/              runner library: config, api client, checks, flows, ui helpers
  tools/              seed_users, compare_runs, story_fit, export_catalogue, access_snapshot
  results/<env>/<timestamp>/results.json|csv   (+ compare.*, story_fit.*)   - git-ignored
  CRM_Test_Catalogue.xlsx   the same catalogue as a workbook, with result columns
```

## Case format

```yaml
- id: RBAC-ROUTE-002            # stable ID - never reuse
  title: Company list is for Admin and Sales only
  area: role-access             # login | role-access | feature | integration | security | data
  feature: Companies
  type: ui                      # ui | api
  priority: P1
  roles: [admin, sales, est_user, est_lead, norole]   # one run per role
  preconditions: [...]
  steps: [...]                  # human-readable; also the manual procedure
  expected: {admin: allowed, sales: allowed, est_user: "redirect:/", ...}   # TODAY's behaviour
  check: ui_route               # implementation (crmqa/checks.py) or `manual`
  params: {path: /companies}
  merge: keep                   # keep | change | review
  after_expected: {...}         # only for merge: change - the planned new behaviour
  phase: 0                      # plan phase that changes it
  stories: [US-COMP-01]
```

Expected values are written with **logical names** (`admin`, `sales`, `{email:sales}`, `{profile:admin}`),
never with real role-profile names or emails, so the same file runs on both sites. The runner
translates observed values back to these placeholders before comparing.

## Run it

```bash
cd apps/nirmaan_crm/qa
python3 -m venv .venv && .venv/bin/pip install playwright pytest pyyaml requests openpyxl
.venv/bin/playwright install chromium
echo "QA_PASSWORD=<choose one>" > .env

# 1. seed one login per role (inside the bench container)
set -a; . ./.env; set +a
docker exec -e QA_PASSWORD="$QA_PASSWORD" -w /workspace/development/crm-bench/sites nirmaan-dev-frappe-1 \
  ../env/bin/python ../apps/nirmaan_crm/qa/tools/seed_users.py --site crm.localhost \
  --config ../apps/nirmaan_crm/qa/config/env.before.yaml

# 2. baseline
QA_ENV=before .venv/bin/pytest                       # everything (~23 min)
QA_ENV=before .venv/bin/pytest --type api            # API + integration only (~15 s)
QA_ENV=before .venv/bin/pytest --case RBAC-ROUTE,FEAT-BOQ
.venv/bin/python tools/story_fit.py results/before/latest/results.json
.venv/bin/python tools/feature_map.py results/before/latest/results.json   # feature ↔ story ↔ case map (HTML)
docker exec -w /workspace/development/crm-bench/sites nirmaan-dev-frappe-1 ../env/bin/python \
  ../apps/nirmaan_crm/qa/tools/access_snapshot.py --site crm.localhost \
  --out ../apps/nirmaan_crm/qa/results/snapshot.before.json

# 3. after the merge: fill config/env.after.yaml (site, URL, role names, people table, login form)
#    seed with --config ../apps/nirmaan_crm/qa/config/env.after.yaml, then
QA_ENV=after .venv/bin/pytest
.venv/bin/python tools/compare_runs.py baseline/results.before.json results/after/latest/results.json
.venv/bin/python tools/story_fit.py results/after/latest/results.json
.venv/bin/python tools/feature_map.py baseline/results.before.json --after results/after/latest/results.json
python3 tools/access_snapshot.py --compare results/snapshot.before.json results/snapshot.after.json

# 4. workbook for reviewers (picks up the latest before/after results)
.venv/bin/python tools/export_catalogue.py

# clean up QA users and records
docker exec ... seed_users.py --site crm.localhost --config ... --teardown
```

## Baseline (the "before")

`baseline/` holds the reference run of the CRM as it is today, taken on 12 Dec 2026 on the local
dev site (crm.localhost, run `20261212-200542`). It is committed so the after-merge run can be compared
with it even when this laptop's `results/` folder is gone.

| File | What it is |
|---|---|
| `results.before.json` / `.csv` | every case × role: expected, observed, status. 187 cases, 375 runs: 353 pass, 0 fail, 0 error, 22 manual |
| `story_fit.csv` / `.md` | the 46 user stories against that run: 31 fit, 15 fit with gaps |

Checked before committing: the files contain only QA test data (QA logins, `QA-*` records, the shared
`unknown@nirmaan.app` placeholder), no real users or companies. The real-user access snapshot
(`tools/access_snapshot.py`) is **not** committed because it lists real people; take it again on the
data copy used for the merge test.

Re-take the baseline only on the pre-merge CRM, and only from a clean full run.

## Reading the comparison

| Verdict | Meaning |
|---|---|
| OK | `merge: keep` and the merged app behaves exactly as before |
| **BROKEN** | `merge: keep` but behaviour changed — a regression |
| CHANGED_AS_PLANNED | `merge: change` and the merged app does what the plan says |
| CHANGE_MISSING | the plan said this would change, but it did not |
| CHANGE_WRONG | it changed, but not to what the plan says |
| REVIEW | `merge: review` and behaviour changed — decide whether that is acceptable |
| MANUAL | manual case — follow the steps and fill the workbook |

## Notes

- Test data: every record the suite creates starts with `QA-` and is deleted at the end of a run
  (`QA_KEEP_DATA=1` keeps it for debugging). QA logins are `qa.*@nirmaan.test`.
- The CRM's route guard reads the role from localStorage before it is written; the runner opens Home
  once per role before testing routes. RBAC-ROUTE-019 records the cold-start behaviour separately.
- Selectors use visible labels and placeholders, not CSS classes, so markup changes in the merge do
  not cause false failures. Only `login_form` and `selectors.fab` may need overriding in env.after.yaml.
