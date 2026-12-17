"""The role service: every person holds the roles of their CRM profile, whatever their login's profile is.

A Frappe login (User) has one role profile, and on every save Frappe empties the login's roles and refills
them from that one profile (`User.validate` -> `populate_role_profile_roles`). After the merge into Stack,
the login's profile is the person's STACK profile, and the CRM profile lives in its own field. Without this
service, every save of a login (even a password reset) would strip the person's CRM roles.

`apply_crm_roles` runs as a User `validate` hook. Frappe runs the User controller's own `validate` first and
doc_events hooks after it, so this sees Frappe's refill and adds the CRM profile's roles in the same save.

It also REMOVES old CRM roles from a CRM-only person: a login with no role profile is never cleared by Frappe,
so when their CRM designation changes (e.g. Sales -> Estimations) they would keep the old role. For a login with
no role profile that has a CRM people record, the CRM's own roles (`crm_only_roles`: roles a CRM profile gives and
no other profile gives) that the current CRM profile does not give are taken off (plan step 2.5). A login with a role
profile is cleared by Frappe already; a login with no CRM record (a service or integration account) is never touched.
A role that a Stack profile also gives, such as System Manager, is never taken off: on Stack's site every Stack person
has a people record, and the CRM must not remove a role it does not own (B2, 15 Dec 2026).

The CRM profile is read through `people.get_crm_role`: today `CRM Users.nirmaan_role_name`, after the merge
`Nirmaan Users.crm_profile`. Only that module changes at the merge.

Caveat: code that changes a login without a normal save (direct database writes, bulk imports that skip
validation) also skips this service, so the person's CRM roles are out of date until their login is saved again.
"""

import frappe

from nirmaan_crm.hooks import CRM_ROLE_PROFILES
from nirmaan_crm.people import STACK_ROLE_FIELD, crm_role_for_login, is_crm_member

SKIP_USERS = ("Administrator", "Guest")


def crm_profile_roles(crm_profile: str | None) -> list[str]:
	"""The roles a CRM profile gives, or none when the profile is empty or does not exist."""
	if not crm_profile or not frappe.db.exists("Role Profile", crm_profile):
		return []
	return frappe.get_all(
		"Has Role",
		filters={"parenttype": "Role Profile", "parent": crm_profile},
		pluck="role",
	)


def all_crm_roles() -> set[str]:
	"""Every role that some CRM profile gives."""
	return set(
		frappe.get_all(
			"Has Role",
			filters={"parenttype": "Role Profile", "parent": ["in", CRM_ROLE_PROFILES]},
			pluck="role",
		)
	)


def crm_only_roles() -> set[str]:
	"""The roles the CRM owns: given by a CRM profile and by no other role profile. On Stack's site System Manager is
	given by Stack's profiles (HR, PMO, Admin, ...) as well as by the CRM's Admin profile, so it is not one of them."""
	others = frappe.get_all(
		"Has Role",
		filters={"parenttype": "Role Profile", "parent": ["not in", CRM_ROLE_PROFILES]},
		pluck="role",
	)
	return all_crm_roles() - set(others)


def apply_crm_roles(doc, method=None):
	"""User `validate` hook: give the login the roles of the person's CRM profile, and take old CRM roles off a
	CRM-only person's login."""
	if not doc.name or doc.name in SKIP_USERS:
		return
	roles = crm_profile_roles(crm_role_for_login(doc))
	if not doc.role_profile_name and is_crm_member(doc.name):
		stale = crm_only_roles() - set(roles)
		if stale:
			doc.set("roles", [row for row in doc.get("roles") if row.role not in stale])
	if roles:
		doc.append_roles(*roles)  # skips roles the login already has
		# Frappe decided System User / Website User earlier in this save, before these roles were added; decide
		# again, or a CRM-only person whose CRM roles open the desk stays a Website User (Stack's site).
		doc.set_system_user()


def crm_role_changed(doc) -> bool:
	"""Did this save of a Nirmaan Users record really change its CRM Role?

	A new record counts as "no CRM Role before", so a person added with no CRM Role is no change. Frappe's own
	`has_value_changed` says "changed" for every new record; using it here made every new Stack login be saved a
	second time behind the caller's back (B3, 16 Dec 2026). Empty and blank count as the same value."""
	before = doc.get_doc_before_save()
	old = (before.get(STACK_ROLE_FIELD) if before else None) or None
	new = doc.get(STACK_ROLE_FIELD) or None
	return old != new


def on_people_update(doc, method=None):
	"""Nirmaan Users `on_update` (Stack's site only; the doctype does not exist on the CRM's own site): when a
	person's CRM Role is given, changed or cleared, save their login so the role service gives or takes the CRM
	roles at once. Stack saves only the Nirmaan Users record when an Admin gives or changes a CRM Role.

	Nothing is saved when the CRM Role did not change: adding a person with no CRM Role (Stack creates their record
	right after their login), or editing their other fields. A record created already holding a CRM Role (Desk, an
	import) is a change, so that person gets their CRM roles too. The login save runs Stack's hooks, which may save
	this record again; the CRM Role is then unchanged, so the chain stops there."""
	if crm_role_changed(doc) and frappe.db.exists("User", doc.name):
		frappe.get_doc("User", doc.name).save(ignore_permissions=True)
