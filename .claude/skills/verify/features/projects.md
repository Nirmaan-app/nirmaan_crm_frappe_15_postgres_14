# Projects

Every role lists projects (CRM BOQ) in a table: Project Name, Sales, Company Name, Project Value, Status, Added
Date, Last Updated, Deal Status. A row's arrow expands its estimations (the BOQ/BCS package rows). The toolbar has
BOQ Status and BCS Status filters (estimation statuses), search, Export Projects List and the BOQ/BCS task export.
What a user sees is limited by the server: Sales users see only projects assigned to them.

Last walked (walk_projects.py): 2026-12-10 UTC at 14f3da93c, passed.

## Sub-features

- `list` the sidebar `Projects` opens the table; its count bubble equals the projects the user may see: all of them
  for Admin, Estimations User and Estimations Lead; only their own (`assigned_sales`) for Sales.
- `sales-column` the Sales column is hidden for Sales users.
- `search` the search box matches project name, company, status, owner, sales, contact, city and remarks.
- `expand` a row's arrow opens its estimations table under the row.
- `bcs-filter` BCS Status = Done keeps projects that have a BCS-type estimation with status Done.
- `export` Export Projects List downloads every row the table currently matches.

## How to get to it (user POV)

- The sidebar entry `Projects` (every role).
- Home's Project Review tab (Admin) shows the same table scoped to review statuses, not mapped yet.
- A project name links to its page (`/boqs/boq?id=<name>`), not mapped yet.

## Driving it with drive.py

Preconditions: as in [login-and-roles](./login-and-roles.md). Expected counts are read from the walk site as each
role's user.

Walked end to end by `bin/walk_projects.py`.

## Gotchas

- On develop the table downloads every project, estimation and contact and filters in the browser, and row
  virtualization is off (the rows expand), so typing in search re-renders every row (PR #135 changes this).
- The BCS Status filter offers New, In-Progress, Done, Hold and Not Applicable; it has no `Pending`, although the
  data has BCS estimations at Pending.
