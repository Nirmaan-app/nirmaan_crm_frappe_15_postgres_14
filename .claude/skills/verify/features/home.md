# Home

Home is the landing page after sign-in. It greets the user (`Welcome, <name>!`) and shows a different set of review
tabs per role: Admin sees all four (Sales Review, Estimations Review, BOQ/BCS Review, Project Review), a Sales user
only Sales Review, Estimations users Estimations Review and BOQ/BCS Review. Admin and Sales also get the `Reports`
and `Calendar` buttons in the header; Estimations users get `Calendar`.

Last walked (walk_home.py): 2026-12-10 UTC at 999f7c760, passed.

## Sub-features

- `tabs` the Home tabs per role:

  | Role | Tabs |
  |---|---|
  | Admin | Sales Review, Estimations Review, BOQ/BCS Review, Project Review |
  | Sales | Sales Review |
  | Estimations User | Estimations Review, BOQ/BCS Review |
  | Estimations Lead | Estimations Review, BOQ/BCS Review |

- `admin-tabs` each of Admin's four tabs opens without an error: Sales Review (Sales Performance, Exception Report
  for Companies, Sales Tasks), Estimations Review (team task allocation), BOQ/BCS Review, Project Review (the
  projects table scoped to review statuses).
- `header` the header buttons per role: Admin and Sales `Reports` and `Calendar`; Estimations `Calendar` only.

## How to get to it (user POV)

- Sign in: Home opens on its first tab (Admin and Estimations on `?homeTab=estimations_review`, Sales on
  `?homeTab=sales_review`).
- The sidebar entry `Home` from any page.

## Driving it with drive.py

Preconditions: as in [login-and-roles](./login-and-roles.md). Walked end to end by `bin/walk_home.py`.

## Gotchas

- The tab in the URL (`homeTab=`) decides which tab opens; a role that lacks that tab falls back to its own.
- Estimations users have a separate home layout (`EstimationsHomePage`) with ALL / WIP / PENDING / COMPLETED
  counters per team member.
