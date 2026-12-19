"""The CRM's Admin, in one place.

Server code asks "is this person an Admin?" only through these helpers. Today the CRM has two ways of
saying it, and both are kept exactly as they were:

- `is_admin(user)`: the person holds the Admin role. Used where the code checked
  `"Nirmaan Admin User" in frappe.get_roles()`.
- `is_admin_profile(role_profile)`: the person's stored CRM role is the Admin profile. Used where the
  code compared the CRM Users role field with "Nirmaan Admin User Profile".

On Stack's site, Admin is Stack's Admin (plan step 2.4): `is_admin` accepts Stack's Admin role, and people.py
reports a Stack Admin or Software Developer with the CRM's Admin profile, so `is_admin_profile` and the screens'
`isAdminRole` (crm/src/utils/roles.ts) need no change.
"""

import frappe

from nirmaan_crm.site import on_stack_site

ADMIN_ROLE = "Nirmaan Admin User"
ADMIN_PROFILE = "Nirmaan Admin User Profile"
#: Stack's Admin-only role, held by Stack's Admin and Software Developer profiles (Stack ADR-0060).
STACK_ADMIN_ROLE = "Nirmaan Admin"
#: Given by both Estimations profiles (and the Admin profile).
ESTIMATIONS_ROLE = "CRM Estimations User"


def is_admin(user: str | None = None) -> bool:
	"""True when `user` (default: the signed-in person) holds the CRM Admin role, or on Stack's site Stack's Admin
	role: the CRM trusts Stack's Admin (plan step 2.4). The role service also gives Stack's Admins the CRM Admin
	profile's roles, but only when their login is next saved; this check does not wait for that."""
	roles = frappe.get_roles(user or frappe.session.user)
	return ADMIN_ROLE in roles or (STACK_ADMIN_ROLE in roles and on_stack_site())


def is_admin_profile(role_profile: str | None) -> bool:
	"""True when a stored CRM role (CRM Users.nirmaan_role_name) is the Admin profile."""
	return role_profile == ADMIN_PROFILE


def sees_all_crm_records(user: str | None = None) -> bool:
	"""Admin and Estimations see every project and its status history; Sales sees only their own.

	Until B1 (15 Dec 2026) this was "holds System Manager", which the Estimations profiles carried. System Manager is
	a Frappe-wide role: on Stack's site it also opened Stack's tables to Estimations, and the CRM's tables to Stack's
	HR, PMO and other profiles that carry it. The CRM's own roles say the same thing without either."""
	user = user or frappe.session.user
	return user == "Administrator" or is_admin(user) or ESTIMATIONS_ROLE in frappe.get_roles(user)
