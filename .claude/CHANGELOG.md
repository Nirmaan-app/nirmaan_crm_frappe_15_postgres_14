# Backend Changelog

Audit trail of documentation updates and insights from Claude Code sessions.

## Format

```
## YYYY-MM-DD — Session summary
- What changed and why
- Files affected
```

## 2026-01-26 — BCS Status field + Company nickname

- Added `company_nick` (Data) field to CRM Company DocType for nickname/abbreviation
- Added `bcs_status` (Data) field to CRM BOQ DocType (default: "Pending", options: Pending/Review Pending/Completed)
- Added `set_default_bcs_status` patch to backfill existing BOQs
- Updated `doctypes.md` with both new fields

## 2026-12-17 — B10: a renamed person keeps their CRM work (Stack's site)

- Why: after the merge, Stack's "Rename email" reaches CRM people. Frappe's rename moves links, `owner` and
  `modified_by`, but the CRM keeps a record's salesperson / estimations person as plain email text, and a Sales person
  sees only projects and tasks whose `assigned_sales` is their own email. A renamed salesperson's work vanished from
  their view (proved on the merged copy).
- `people.PERSON_EMAIL_FIELDS` lists the plain-email person fields; `people.on_login_rename` (User `after_rename`)
  moves them to the new address on Stack's site only. The CRM's own site is unchanged.
- Files: people.py, hooks.py, test_people_rename.py (new; 2 of its 4 tests fail on the old code, all pass now)

## 2026-12-16 — B3: a new Stack login is no longer saved twice

- Why: on Stack's site, adding a person creates their login and then Stack creates their Nirmaan Users record. The
  CRM's hook on that record used Frappe's `has_value_changed`, which says "changed" for every new record, so it saved
  the login again behind the caller's back. Code that created a login and saved the same copy again
  (`insert()` then `add_roles()`) got "Document has been modified after you have opened it"; Stack's own test set-ups
  are built that way.
- `role_service.crm_role_changed(doc)`: compares the CRM Role before and after; a new record counts as "none
  before", and empty and blank are the same. `on_people_update` saves the login only on a real change (given,
  changed, cleared, or a record created already holding a CRM Role).
- Files: role_service.py, test_people_update.py (new; 3 of its tests fail on the old check, all 16 pass now)

## 2026-12-15 — B2: the role service takes off only the CRM's own roles

- Why: on Stack's site every Stack person has a people record, so the clean-up for a login with no role profile ran
  for any such login and took off every role a CRM profile gives, System Manager included (the CRM Admin profile
  gives it). No real person was affected (every Stack role comes through a profile, and an exit removes all roles),
  but Desk and REST let a User Admin give roles by hand, and 2 Stack test modules built that way failed.
- `role_service.crm_only_roles()`: roles a CRM profile gives and no other profile gives; `apply_crm_roles` removes
  only those. Clearing a CRM-only person's CRM Role still takes their CRM roles off.
- Files: role_service.py, test_crm_only_roles.py (new; fails on the old code, passes now)

## 2026-12-15 — B1: System Manager off the Estimations profiles and the CRM's tables

- Why: on Stack's site System Manager (carried by both Estimations profiles) let estimators read, edit and delete
  Stack's projects, purchase orders, payments, vendors and people, and open Desk; the CRM tables' System Manager grant
  let Stack's HR, PMO and other profiles read all CRM data. On the CRM's own site it let an estimator promote anyone
  to Admin. Applied on both sites; the CRM Admin profile keeps System Manager (decided 2026-12-15).
- Estimations keep everything their screens use, through the CRM's own roles: every project
  (`roles.sees_all_crm_records` in `permissions.py`), packages (new grants on CRM BOQ Package), and the project status
  history (`api/record_history.get_record_history`, used by `BOQ.tsx` instead of reading Version directly).
- `update_crm_member_profile` is Admin-only. Estimations are now website users like Sales, so a Sales <-> Estimations
  change no longer flips the login type and signs the person out everywhere (B7).
- Patch `remove_system_manager_from_estimations`: Custom DocPerm on CRM tables, the two profiles (direct delete; a
  profile save locks it and fails the fixture sync), and each estimator's login. Run it by hand after the data move
  on Stack's site (installing marks patches done without running them).
- Files: roles.py, permissions.py, api/record_history.py (new), api/users/update_crm_member_profile.py,
  fixtures/role_profile.json, 9 doctype JSONs, patches.txt + patch, crm/src/pages/BOQS/BOQ.tsx,
  test_no_system_manager.py (new), qa/cases/03_api_access.yaml (API-CALL-004, SEC-SYS-001, SEC-DESK-001, API-LIST-003 notes)

<!-- New entries go above this line -->
