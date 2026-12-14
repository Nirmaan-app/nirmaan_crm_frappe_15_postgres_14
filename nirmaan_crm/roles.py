"""The CRM's Admin, in one place.

Server code asks "is this person an Admin?" only through these helpers. Today the CRM has two ways of
saying it, and both are kept exactly as they were:

- `is_admin(user)`: the person holds the Admin role. Used where the code checked
  `"Nirmaan Admin User" in frappe.get_roles()`.
- `is_admin_profile(role_profile)`: the person's stored CRM role is the Admin profile. Used where the
  code compared the CRM Users role field with "Nirmaan Admin User Profile".

When the CRM moves onto Stack's site, Admin becomes Stack's Admin profile (plan step B2); that switch is
made here instead of in each file. The screens have the same helper in `crm/src/utils/roles.ts`.
"""

import frappe

ADMIN_ROLE = "Nirmaan Admin User"
ADMIN_PROFILE = "Nirmaan Admin User Profile"


def is_admin(user: str | None = None) -> bool:
	"""True when `user` (default: the signed-in person) holds the CRM Admin role."""
	return ADMIN_ROLE in frappe.get_roles(user or frappe.session.user)


def is_admin_profile(role_profile: str | None) -> bool:
	"""True when a stored CRM role (CRM Users.nirmaan_role_name) is the Admin profile."""
	return role_profile == ADMIN_PROFILE
