# End-to-end journeys: design and coverage

Single-step cases (`FEAT-*`, `RULE-*`, `INT-*`, `API-*`) prove each part works on prepared data.
A journey proves the parts still work **together**: one or more people, real screens, each step
using only what the previous step created. Each step is checked on the server before the next one
starts. If a step fails, the journey stops there, records the error, names the step in `stopped_at`,
saves a screenshot of every open page to `results/e2e_screens/`, and still removes its data.

Cases: `cases/08_end_to_end.yaml`. Code: `crmqa/flows_ui.py` (`_run_journey` and the `ui_e2e_*` functions).
Run: `QA_ENV=before .venv/bin/pytest --case E2E` (about 8 minutes for all 14 journeys).

## How the gaps were found

1. Listed every feature from the app itself: routes (`App.tsx`), dialogs (`store` → `open*Dialog`),
   server APIs (`nirmaan_crm/api`), and server side effects (`hooks.py` doc_events, `crm_boq.py`).
2. Marked which features each existing journey touches, and which hand-offs between features or
   between people no journey crossed.
3. Ranked the missing paths by risk: things the merge into Stack touches (people, roles, renames),
   things that move work between people (package leads, reassignment), and things computed from
   other features (status roll-up, margin, counters).

## Journeys

Each journey's `stories:` list names every user story it walks through, so `tools/story_fit.py` and the
feature map count it. 35 of the 46 stories are walked by at least one journey. The other 11 are covered by single-step
cases only: company and contact lists and the contact page (US-COMP-01, US-CONT-01, US-CONT-02),
meeting priority (US-COMP-06), Admin's team sections on Home (US-HOME-02), the calendar (US-TASK-06),
reports (US-REP-01, US-REP-02) and the Stack link (US-INT-01..03, testable only after the merge).

| ID | Who | Features crossed | Why it matters |
|---|---|---|---|
| E2E-SALES-001 | Sales | Companies → Contacts → Tasks → follow-up → last meeting date | The daily sales loop |
| E2E-RESCHED-001 | Sales | Tasks: Incomplete → reschedule | The other half of the task loop |
| E2E-ADMIN-001 | Admin, Sales, Sales 2 | Companies → Contacts → Tasks → reassignment → visibility | Work moving between people |
| E2E-EST-001 | Est. User, Est. Lead | Estimation tasks, role limits | Estimations' daily loop |
| E2E-BOQ-001 | Sales, Est. Lead | Projects → estimation rows → roll-up → Won | Sales and Estimations hand-off |
| **E2E-TEAM-001** | Admin, a new user | My Team → login form → Companies → member page → role change → open session → their company → promote to lead | People and roles move to Stack in the merge |
| **E2E-PKG-001** | Admin, Sales, two leads | Packages → Projects → estimation routing → Home allocation | Who receives estimation work; lead change is not retroactive |
| **E2E-BCS-001** | Sales, Est. Lead, Admin | Projects (BCS) → deadline cascade → BOQ/BCS values → margin by role → Won | Money: value roll-up, margin, who may see it |
| **E2E-UNK-001** | Sales | Companies → Tasks with Unknown contact → Resolve → Contacts | Logging work before the contact is known |
| **E2E-HOME-001** | Sales | Tasks → Home pending list → update from Home | Home and Tasks agree |
| **E2E-REV-001** | Sales, Est. Lead, Admin | Estimation revision loop → project status → Admin Project Review → status history | Status derived over time, the newest admin view |
| **E2E-REN-001** | Sales, Admin | Companies rename → Projects, Tasks → global search | Renames change in the merge (Phase 2) |
| **E2E-DEAL-001** | Sales, Est. Lead | Deal status, remarks → BOQ submitted → Home and company counters | Counters computed from other features |
| **E2E-AUTH-001** | Sales, a login with no role | Login form → work → log out → old session refused → no-role login | Login and logout move to Stack in Phase 1 |

New in this wave in bold.

## What the journeys showed about today's CRM

- **Edit Company cannot save without "Projects Per Month".** Changing the salesperson shows
  "Expected number, received nan" until a number is typed (E2E-ADMIN-001 records it).
- **"Hot Deals" counts projects in Submitted or Negotiation, not deals marked Hot.** Marking a deal
  Hot leaves the counter unchanged; submitting the BOQ moves it (E2E-DEAL-001;
  `StatsGrid.tsx`, `DynamicCompanyStats.tsx`).
- **Adding a contact does not move Unknown tasks.** Only Resolve Contact does. The comment in
  `crm/src/constants/unknownContact.ts` about `reassign_unknown_tasks` is out of date (E2E-UNK-001).
- **Project status history is hidden from Sales** (`BOQ.tsx`); Admin and Estimations see it (E2E-REV-001).
- **The package lead list offers only Estimations Leads**, and a lead change affects new projects only (E2E-PKG-001).
- **Revision Pending needs a Sub-Status** in the estimation form (E2E-REV-001).
- **A role change does not reach an open app until it reloads**, and the first reload straight onto a
  Sales page (e.g. /companies) is still let in; only the next page load redirects. The route guard reads the
  stored role before it is refreshed (E2E-TEAM-001 step 6; same cause as RBAC-ROUTE-019).
- **A company stays with someone who stops being Sales.** They are no longer offered in Edit Company's
  salesperson list, so Admin has to reassign each such company by hand (E2E-TEAM-001 step 8).
- **Logout really ends the session:** the old session cookie no longer works on the server (E2E-AUTH-001).

## Test data and logins

- Every record a journey creates is named `QA-E2E-…` (or `qa-e2e-…@nirmaan.test`) and is removed
  before and after the journey, even when a step fails.
- E2E-TEAM-001 creates and deletes a real login `qa.e2e.newuser@nirmaan.test`. Creating it queues
  Frappe's welcome email to that address (`.test` cannot receive mail); the test sets a password
  through the API instead of the email link.
- E2E-PKG-001 needs a second lead login, `est_lead2` (`qa.estlead2@nirmaan.test`) in both env files;
  `tools/seed_users.py` creates it.

## Not covered by a journey yet

- Reports (Sales cohort, flow report): numbers depend on live data volumes; better as API checks.
- Calendar drag and drop, mobile layouts, file uploads: still manual cases.
- The welcome-email link for a new user (the test sets the password through the API; dev mail is muted).
- Deleting records and what follows (e.g. deleting a package in Specialization Management while
  projects still use it): not traced yet.
