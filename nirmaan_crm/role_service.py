"""The role service: every person holds the roles of their CRM profile, whatever their login's profile is.

A Frappe login (User) has one role profile, and on every save Frappe empties the login's roles and refills
them from that one profile (`User.validate` -> `populate_role_profile_roles`). After the merge into Stack,
the login's profile is the person's STACK profile, and the CRM profile lives in its own field. Without this
service, every save of a login (even a password reset) would strip the person's CRM roles.

`apply_crm_roles` runs as a User `validate` hook. Frappe runs the User controller's own `validate` first and
doc_events hooks after it, so this sees Frappe's refill and adds the CRM profile's roles in the same save.
It only adds roles; it never removes one.

The CRM profile is read through `people.get_crm_role`: today `CRM Users.nirmaan_role_name`, after the merge
`Nirmaan Users.crm_profile` (plan steps A4 and B3). Only that module changes at the merge.

Caveat: code that changes a login without a normal save (direct database writes, bulk imports that skip
validation) also skips this service, so the person lacks their CRM roles until their login is saved again.

Required at the merge (B3): the service only ADDS roles. That is enough while every login has a profile,
because Frappe clears the old roles first. After the merge, a CRM-only person's login has no profile, so
Frappe never clears anything: when their CRM designation changes (e.g. Sales -> Estimations) they would keep
the old CRM role. At B3, for logins with no profile, also REMOVE the CRM roles their current CRM profile
does not give: the roles found in any CRM profile (fixtures/role_profile.json), minus those of the current
CRM profile and of the login's own profile. Test a designation change on such a login before release.
(Decided 14 Dec 2026: keep this module add-only until the merge.)
"""

import frappe

from nirmaan_crm.people import get_crm_role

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


def apply_crm_roles(doc, method=None):
	"""User `validate` hook: add the roles of the person's CRM profile to their login."""
	if not doc.name or doc.name in SKIP_USERS:
		return
	roles = crm_profile_roles(get_crm_role(doc.name, missing_ok=True))
	if roles:
		doc.append_roles(*roles)  # skips roles the login already has
