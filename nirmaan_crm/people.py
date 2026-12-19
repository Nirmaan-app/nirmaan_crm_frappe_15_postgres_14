"""The CRM's people, in one place.

Server code reads the people table (who someone is, their CRM role, lists of people by role) only through
this module. Today the table is "CRM Users" and the role lives in `nirmaan_role_name`. When the CRM moves
onto Stack's site, people move to Stack's "Nirmaan Users" and the role to `crm_profile` (plan step B2):
that switch is made here instead of in each file. The screens have the same in `crm/src/hooks/useCrmPeople.ts`.

Setting someone's CRM role (My Team: Add New CRM User, Edit designation) goes through `set_crm_role`.
Removing members and the has_company flag are not here yet; they change in their own steps (plan A6, A7).
"""

import frappe

PEOPLE_DOCTYPE = "CRM Users"
ROLE_FIELD = "nirmaan_role_name"

# While the CRM runs on its own site, a person's login profile IS their CRM profile, so setting the CRM role
# also sets the login's `role_profile_name`, exactly as before. On Stack's site the login's profile is the
# person's STACK profile and must never be overwritten by a CRM role: set this to False at the merge (plan B2).
# The CRM roles then come only from the role service (role_service.py).
WRITE_LOGIN_PROFILE = True


def get_crm_role(user: str, *, missing_ok: bool = False) -> str | None:
	"""The stored CRM role of `user`.

	By default a person with no record raises DoesNotExistError, as the record-ownership checks always
	did (they loaded the whole record). With `missing_ok=True` it returns None instead, as the reports did.
	"""
	if missing_ok:
		return frappe.db.get_value(PEOPLE_DOCTYPE, user, ROLE_FIELD)
	return frappe.get_doc(PEOPLE_DOCTYPE, user).get(ROLE_FIELD)


def list_crm_people(**kwargs):
	"""`frappe.get_list` on the people table, so the signed-in person's read permission still applies.

	Filter on the role with `ROLE_FIELD`, e.g. `filters={ROLE_FIELD: "CRM Sales User Profile"}`.
	"""
	return frappe.get_list(PEOPLE_DOCTYPE, **kwargs)


def crm_member_for(email: str, *, create: bool = False):
	"""The person's CRM people record, found by email; a new unsaved one when `create` is set; else None."""
	name = frappe.db.exists(PEOPLE_DOCTYPE, {"email": email})
	if name:
		return frappe.get_doc(PEOPLE_DOCTYPE, name)
	if create:
		return frappe.new_doc(PEOPLE_DOCTYPE)
	return None


def set_crm_role(user_doc, crm_profile: str, crm_member=None) -> None:
	"""Set a person's CRM role, then save their login (`user_doc`, new or existing).

	Callers set any other fields (name, mobile) on both records before calling; both are saved here.
	The CRM record is saved FIRST: saving the login runs the role service, which reads the CRM role and adds
	its roles, so it must already see the new role (a new person then gets their CRM roles as their login
	is created). `crm_member` is the person's CRM people record, new or existing, or None if they have none.
	"""
	if crm_member is not None:
		crm_member.set(ROLE_FIELD, crm_profile)
		_save(crm_member)
	if WRITE_LOGIN_PROFILE:
		user_doc.role_profile_name = crm_profile
	_save(user_doc)


def _save(doc) -> None:
	if doc.is_new():
		doc.insert(ignore_permissions=True)
	else:
		doc.save(ignore_permissions=True)
