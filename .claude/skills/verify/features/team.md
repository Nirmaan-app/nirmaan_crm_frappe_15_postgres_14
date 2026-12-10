# My Team and Packages

Admin manages the CRM's people and specializations. My Team lists every CRM user as a card (initials, name, role
label: Admin User, Sales User, Estimate User, Estimate Lead, No Role) and opens a member's details; it also adds new
CRM users. Specialization Management (Packages) lists the BOQ packages with their assigned lead, and adds, edits or
deletes them. Only Admin has these pages.

Last walked (walk_team.py): 2026-12-10 UTC at 799d84013, passed.

## Sub-features

- `members` the sidebar `My Team` opens Team Members: one card per CRM Users record.
- `packages` the `Specialization Management` button opens `/team/packages`: one row per CRM BOQ Package, with its
  assigned lead.
- `roles` Sales and Estimations users have no `My Team` entry and are sent to Home from `/team` and
  `/team/packages` (walked in [login-and-roles](./login-and-roles.md)).

## How to get to it (user POV)

- The sidebar entry `My Team` (Admin).
- On My Team, the button `Specialization Management` for packages, and `Add New CRM User`.

## Driving it with drive.py

Preconditions: as in [login-and-roles](./login-and-roles.md). Walked by `bin/walk_team.py` (read-only: it adds,
edits and deletes nothing).

## Gotchas

- Member cards are buttons whose text ends in the role label; Administrator shows as `No Role`.
- The packages list is not a `<table>`: each row is a `div.grid.grid-cols-12.items-center` (the header row is the
  same grid without `items-center`).
- The walk site's member list includes the seeded qa logins.
