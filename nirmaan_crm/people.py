"""The CRM's people, in one place.

Server code reads the people table (who someone is, their CRM role, lists of people by role) only through
this module. Today the table is "CRM Users" and the role lives in `nirmaan_role_name`. When the CRM moves
onto Stack's site, people move to Stack's "Nirmaan Users" and the role to `crm_profile` (plan step B2):
that switch is made here instead of in each file. The screens have the same in `crm/src/hooks/useCrmPeople.ts`.

Writes to the people table (adding, editing and removing members, the has_company flag) are not here yet;
they change in their own steps (plan A4 to A7).
"""

import frappe

PEOPLE_DOCTYPE = "CRM Users"
ROLE_FIELD = "nirmaan_role_name"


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
