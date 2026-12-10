# Contacts

Admin and Sales users list contact persons as cards (name, company, last meeting) and open one to see its details.
A Sales user chooses between `Assigned to Me` (the default: contacts whose `assigned_sales` is them) and `All`. Admin
sees every contact and can filter by user. Estimations users have no Contacts page.

Last walked (walk_contacts.py): 2026-12-10 UTC at 999f7c760, passed.

## Sub-features

- `list` the sidebar `Contact` opens the list; Admin sees every contact (CRM Contacts has no row-level permission).
- `sales-mine` a Sales user starts on `Assigned to Me`: the cards are exactly the contacts assigned to them.
- `sales-all` `All` shows every contact.
- `roles` Estimations User and Lead have no `Contact` in the sidebar and are sent to Home from `/contacts`
  (walked in [login-and-roles](./login-and-roles.md)).

## How to get to it (user POV)

- The sidebar entry `Contact` (Admin, Sales).
- A card opens the contact's page (`/contacts/contact?id=<name>`), not mapped yet.

## Driving it with drive.py

Preconditions: as in [login-and-roles](./login-and-roles.md). Count cards with `[role=button][aria-label]` inside
the list (each card is a `role=button` labelled with the contact's full name). Walked by `bin/walk_contacts.py`.

## Gotchas

- The list has no count bubble; count the cards.
- The global placeholder contact `unknown@nirmaan.app` (first name Unknown, no company) is a real CRM Contacts row
  and is counted like any other.
