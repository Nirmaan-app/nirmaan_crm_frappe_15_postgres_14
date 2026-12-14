# Nirmaan CRM verification map

This folder is the maintained source for verifying what Nirmaan CRM's users see and do. Read this index before
driving the app, then use the matching feature file as the recipe.

Last maintained: 2026-12-10 (eight features mapped and walked live on develop: login and roles, Home, Companies,
Contacts, Projects, Tasks, Reports, My Team and Packages).

Upkeep: update a feature file in the same commit as a change that alters how that feature is reached or what proves
it works. A feature walk stamps its file with `Last walked (<script>): <date> UTC at <commit>, passed.` (or
`failed.`); a stale or failed stamp means the map may no longer match the app.

## Baseline preconditions

- The walk site exists (`crm_env.py create`) and a checkout is served (`crm_env.py serve <checkout> --wait`).
- `crm_env.py doctor` prints no `FAIL` line.
- The qa password is available (`QA_PASSWORD`, or `QA_PASSWORD=<pw>` in the git-ignored `qa/.env`).
- The qa role logins are seeded (`crm_env.py seed-users`), and each walk user has the qa password on the walk site
  (`crm_env.py set-password <email>`).
- Never drive the developer's own site (`crm.localhost`, port 8001).

## Roles and the users walks use

Walks pick each role's user at run time on the walk site (`feature_walk.pick_user`), never from a fixed list:

| Role | Rule | On the 2026-12-10 copy |
|---|---|---|
| Admin | the seeded qa login if present, else the first enabled Admin by name | `qa.admin@nirmaan.test` |
| Sales | the sales user who owns the most companies and sees projects (the qa sales logins own nothing) | `harshitha@nirmaan.app` |
| Estimations User | the seeded qa login if present, else the first by name | `qa.estuser@nirmaan.test` |
| Estimations Lead | the seeded qa login if present, else the first by name | `qa.estlead@nirmaan.test` |
| No CRM role | a CRM Users record with no role whose Frappe user has no role profile | `qa.norole@nirmaan.test` |

A pick that is not a seeded qa login gets the qa password on the walk site only (`crm_env.py set-password`). Force a
user with `CRM_WALK_USER_<ROLE>` (e.g. `CRM_WALK_USER_SALES=ranjan@nirmaan.app`); it must be an enabled user of that
role. Each run saves its picks in `<out dir>/db/users.txt`. Never walk as Administrator.

## Driving conventions

- Act as the role the story names. Reach each screen the way that user does (sidebar, button, link); typing an
  address is setup, or proof of a redirect.
- Read every expected number from the walk site at the start of the run, as that role's user.
- Save evidence with `save(page, out, "<nn>-<step>")` from `bin/drive.py`, or record steps with `record.Walk`.

## Proof and skip reporting

- Capture the action and the state after it, not only the last screen.
- A write needs a DB read (`crm_env.py script`) saved beside the screenshots.
- Compare an on-screen count with the DB as the same user.
- Report each sub-feature as *seen*, *failed* (with what was seen) or *not walked* (with the reason). Never report a
  skipped way in as seen through another path.

## Feature entry contract

Each feature file starts with an H1 and one paragraph on the user-visible behaviour, then four H2 sections in this
order: `Sub-features`, `How to get to it (user POV)`, `Driving it with drive.py`, `Gotchas`.

## Graduated PR walks

A merged PR's walk (`.claude/skills/pr-walk/bin/walk_pr_<n>.py`) graduates into the feature walks here (pr-walk
`SKILL.md`, step 9). `graduated.json` maps each of its claim ids to the `bin/walk_<feature>.py` that walks it again,
or to `skip: <reason>`.

## Features

- [Login and roles](./login-and-roles.md): sign-in, landing page, sidebar and page access per role. Walked by
  `bin/walk_login_and_roles.py`.
- [Home](./home.md): the review tabs per role, Admin's four tabs, the header buttons. Walked by `bin/walk_home.py`.
- [Companies](./companies.md): the companies table, Sales' own-companies default, search, export, role access.
  Walked by `bin/walk_companies.py`.
- [Contacts](./contacts.md): the contacts list, Sales' Assigned to Me and All. Walked by `bin/walk_contacts.py`.
- [Projects](./projects.md): the projects table per role, search, expanded estimations, BCS filter, export.
  Walked by `bin/walk_projects.py`.
- [Tasks](./tasks.md): the All / Pending / Completed counters per role, what Pending counts, the Calendar. Walked by
  `bin/walk_tasks.py`.
- [Reports](./reports.md): the Reports page, Sales Cohort and Flow reports, no Reports for Estimations. Walked by
  `bin/walk_reports.py`.
- [My Team and Packages](./team.md): team members, Specialization Management (packages), Admin only. Walked by
  `bin/walk_team.py`.

Not mapped yet: a company's page, a contact's page, a project's page (BOQ details, estimations editing), a task's
page and the task forms, the Tasks variant pages (All / Pending / Completed), a member's details, the report figures,
mobile layout.
