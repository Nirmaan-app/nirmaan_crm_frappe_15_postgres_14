# Login and roles

A user signs in on the login page with their email and password and lands on Home. What they see from then on
depends on their CRM role profile (the `nirmaan_role_name` on their CRM Users record): the sidebar entries, the Home
tabs, and which pages they may open. A page a role may not open sends them back to Home.

Last walked (walk_login_and_roles.py): 2026-12-10 UTC at 14f3da93c, passed.

## Sub-features

- `login` the login page (`you@company.com` / `Enter your password`, button `Sign in`) signs each role in and lands
  on Home: Admin, Estimations User and Estimations Lead on `?homeTab=estimations_review`, Sales on
  `?homeTab=sales_review`.
- `sidebar` the sidebar entries per role:

  | Role | Sidebar |
  |---|---|
  | Admin | Home, My Team, Company, Contact, Projects, Tasks |
  | Sales | Home, Company, Contact, Projects, Tasks |
  | Estimations User | Home, Projects, Tasks |
  | Estimations Lead | Home, Projects, Tasks |
  | No CRM role | (none) |

- `routes` typing a page's address: Admin opens every page; Sales is sent to Home from `/team` and `/team/packages`;
  Estimations User and Lead are sent to Home from `/companies`, `/contacts`, `/team`, `/team/packages` and
  `/reports`. Everyone opens `/boqs`, `/tasks` and `/calendar`.
- `norole` a login with no CRM role gets no sidebar, yet opens `/companies`, `/boqs`, `/contacts`, `/tasks` and
  `/reports` by address (seen on develop 14f3da9; the data shown is still limited by the server's permissions).

## How to get to it (user POV)

- Open the app's address; a signed-out user sees the login page.
- After sign-in, Home; the sidebar is on the left on desktop (bottom bar on mobile, not mapped yet).

## Driving it with drive.py

Preconditions:

- `crm_env.py serve <checkout> --wait`, and `crm_env.py doctor` prints no FAIL.
- The qa logins seeded with `crm_env.py seed-users`; the Sales walk user (`harshitha@nirmaan.app`) given the qa
  password with `crm_env.py set-password` (walk site only).

```python
from drive import session, sidebar
with session("est_user") as (page, out):
    page.goto(page.crm_base + "/companies")   # setup only: proves the redirect, not a user path
```

Walked end to end by `bin/walk_login_and_roles.py`.

## Gotchas

- The role is read from `localStorage` (`role`), stored by `useCurrentUser` after the CRM Users record loads. A page
  that reads it on its first render (Companies) can show the wrong layout on the very first visit; a reload fixes
  it. Walks reload once after login before judging a role-dependent layout.
- Administrator passes every check; never walk as Administrator to prove a role.
- The Estimations Lead profile has the same backend roles as Estimations User; only the profile name differs.
