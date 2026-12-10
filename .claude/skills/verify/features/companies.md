# Companies

Admin and Sales users list the CRM's companies in a table (Company, Type, City, Sales, Freq, Last Met, Next Meet,
BOQs, Remarks), search it, filter and sort its columns, export it to CSV, and open a company's page. A Sales user
starts filtered to the companies assigned to them. Estimations users have no Companies page.

Last walked (walk_companies.py): 2026-12-10 UTC at 14f3da93c, passed.

## Sub-features

- `list` the sidebar `Company` opens the table; its count bubble equals the companies the user may see (every
  company: CRM Company has no row-level permission).
- `sales-default` a Sales user starts filtered to `Sales = <their name>`: the count equals the companies assigned to
  them. Clear filters returns to that same default.
- `search` the search box matches company name, nickname, city, sales email, priority and type.
- `export` Export CSV downloads every row the table currently matches.
- `roles` Estimations User and Lead have no `Company` in the sidebar and are sent to Home from `/companies`.

## How to get to it (user POV)

- The sidebar entry `Company` (Admin, Sales).
- A company name in the table links to its page (`/companies/company?id=<name>`), not mapped yet.

## Driving it with drive.py

Preconditions: as in [login-and-roles](./login-and-roles.md). Expected counts are read from the walk site at the
start of the walk (`fw.db`), as each role's user, never hard-coded.

Walked end to end by `bin/walk_companies.py`.

## Gotchas

- On develop the table loads every company at once and filters in the browser; typing in search re-filters the
  whole list (PR #135 moves this to server-side pagination; update this file when it merges).
- A Sales user's very first visit can show the older list-and-detail layout (role not yet in localStorage); the
  walk reloads once.
- The table body is virtualized: only the rows on screen are in the DOM, so count rows by the count bubble or the
  API, not by DOM rows.
