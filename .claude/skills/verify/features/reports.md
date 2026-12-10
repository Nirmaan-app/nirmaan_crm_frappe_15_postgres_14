# Reports

Admin and Sales users open Reports from Home's header. The Reports page lists two reports: the Sales Cohort Report
(how projects added in a month progress through statuses) and the Flow Report (projects received in the last ~3
months: won, lost, in negotiation). The backend limits a non-admin caller to their own data. Estimations users have
no Reports.

Last walked (walk_reports.py): 2026-12-10 UTC at 799d84013, passed.

## Sub-features

- `hub` Home's `Reports` button opens `/reports` with the two report cards.
- `cohort` `Sales Cohort Report` opens `/reports/sales-cohort`, which loads without an error.
- `flow` `Flow Report` opens `/reports/flow`, which loads without an error.
- `roles` Estimations users have no `Reports` button on Home and are sent to Home from `/reports` (walked in
  [login-and-roles](./login-and-roles.md)).

## How to get to it (user POV)

- Home's header button `Reports` (Admin, Sales).
- Each report has a back arrow to `/reports`.

## Driving it with drive.py

Preconditions: as in [login-and-roles](./login-and-roles.md). Walked by `bin/walk_reports.py`.

## Gotchas

- The backend endpoint `nirmaan_crm/api/reports/sales_cohort.py` forces non-admin callers to their own user, so a
  Sales user's figures are theirs only; the walk checks the report loads, not its figures.
