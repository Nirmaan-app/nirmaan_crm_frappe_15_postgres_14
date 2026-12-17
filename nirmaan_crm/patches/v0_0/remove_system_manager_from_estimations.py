"""B1 (15 Dec 2026): System Manager comes off the Estimations profiles and the CRM's tables.

The two Estimations profiles carried System Manager, a Frappe-wide role. On the CRM's own site it let an estimator
open Desk and promote anyone to Admin; on Stack's site it also opened all of Stack's tables to them, and the CRM's
tables (which granted System Manager) to Stack's HR, PMO and other profiles that carry it. The CRM's screens now give
Estimations what they need through the CRM's own roles (roles.sees_all_crm_records, api.record_history).

The doctype files and the profile fixture carry the change. This patch does what they cannot:
1. removes System Manager from the database-only permission overrides (Custom DocPerm) on the CRM's tables, which
   replace a table's own permissions when present, and gives those tables' own CRM roles a row there too;
2. removes it from the two profiles now, because fixtures are synced only after this patch runs (directly in
   the database: a profile save would lock the profile and fail the fixture sync);
3. removes it from every Estimations person's login, unless their own role profile still carries it (a Stack HR or
   PMO person who also works in the CRM keeps it, from Stack). Frappe refreshes people from a changed profile only in
   a background job, and on Stack's site a CRM-only person has no role profile at all.
Running it again changes nothing.
"""

import frappe

from nirmaan_crm.people import ROLE_FIELD, STACK_PEOPLE_DOCTYPE, STACK_ROLE_FIELD, people_doctype
from nirmaan_crm.site import on_stack_site

SYSTEM_MANAGER = "System Manager"
ESTIMATIONS_PROFILES = ("CRM Estimations User Profile", "CRM Estimations Lead Profile")
PERM_FIELDS = ("read", "write", "create", "delete", "submit", "cancel", "amend", "report", "export", "import",
               "share", "print", "email", "select", "if_owner")


def execute():
	crm_doctypes = _crm_doctypes()
	_fix_custom_permissions(crm_doctypes)
	_fix_profiles()
	_fix_logins()


def _crm_doctypes() -> list[str]:
	modules = frappe.get_all("Module Def", filters={"app_name": "nirmaan_crm"}, pluck="name")
	return frappe.get_all("DocType", filters={"module": ["in", modules]}, pluck="name")


def _fix_custom_permissions(crm_doctypes: list[str]) -> None:
	for doctype in crm_doctypes:
		custom = frappe.get_all("Custom DocPerm", filters={"parent": doctype, "permlevel": 0}, fields=["name", "role"])
		if not custom:
			continue
		frappe.db.delete("Custom DocPerm", {"parent": doctype, "role": SYSTEM_MANAGER})
		have = {row.role for row in custom} - {SYSTEM_MANAGER}
		standard = frappe.get_all("DocPerm", filters={"parent": doctype, "permlevel": 0}, fields=["role", *PERM_FIELDS])
		for row in standard:
			if row.role in have or row.role == SYSTEM_MANAGER:
				continue
			frappe.get_doc({"doctype": "Custom DocPerm", "parent": doctype, "parenttype": "DocType",
							"parentfield": "permissions", "permlevel": 0, "role": row.role,
							**{f: row.get(f) or 0 for f in PERM_FIELDS}}).insert(ignore_permissions=True)
		frappe.clear_cache(doctype=doctype)


def _fix_profiles() -> None:
	# A direct delete, not a profile save: saving a Role Profile queues a background job and locks the profile until it
	# runs, and the fixture sync later in the same migrate saves the profile again and fails on that lock. The logins
	# are updated below, so the background job is not needed.
	frappe.db.delete("Has Role", {"parenttype": "Role Profile", "parent": ["in", ESTIMATIONS_PROFILES],
								  "role": SYSTEM_MANAGER})
	for name in ESTIMATIONS_PROFILES:
		frappe.clear_document_cache("Role Profile", name)


def _estimations_people() -> list[str]:
	if on_stack_site():
		return frappe.get_all(STACK_PEOPLE_DOCTYPE, filters={STACK_ROLE_FIELD: ["in", ESTIMATIONS_PROFILES]}, pluck="name")
	return frappe.get_all(people_doctype(), filters={ROLE_FIELD: ["in", ESTIMATIONS_PROFILES]}, pluck="name")


def _own_profile_carries_system_manager(user: str) -> bool:
	profile = frappe.db.get_value("User", user, "role_profile_name")
	return bool(profile) and bool(frappe.db.exists(
		"Has Role", {"parenttype": "Role Profile", "parent": profile, "role": SYSTEM_MANAGER}))


def _fix_logins() -> None:
	for user in _estimations_people():
		if not frappe.db.exists("Has Role", {"parenttype": "User", "parent": user, "role": SYSTEM_MANAGER}):
			continue
		if _own_profile_carries_system_manager(user):
			continue
		frappe.get_doc("User", user).remove_roles(SYSTEM_MANAGER)
