"""The CRM's tables give their rights to roles people really hold (19 Dec 2026).

CRM BOQ Package's rules named roles spelled like the role profiles ("CRM Sales User Profile" and three more). A rule
can name only a role, never a profile, and nobody holds those roles, so the rules gave nothing. Sales read packages
on the CRM's own site only through a permission override made in the desk, which stays in that site's database; on
Stack's site the override is not there and the Packages list in Add New Project offered only "Others".

Runs on both sites. Rights are worked out from roles alone, so no person is made."""

from unittest.mock import patch

import frappe
from frappe.permissions import get_role_permissions
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.test_no_system_manager import _crm_doctypes

PACKAGE = "CRM BOQ Package"
CHANGE = ("write", "create", "delete")


def _roles_in_profiles() -> set[str]:
    """Every role some role profile on this site gives (the CRM's and, on Stack's site, Stack's)."""
    return set(frappe.get_all("Has Role", filters={"parenttype": "Role Profile"}, pluck="role"))


def _rights(doctype: str, role: str) -> dict:
    """What a person holding only `role` may do on `doctype`, by the rules Frappe applies on this site."""
    user = f"permroles-{role.lower().replace(' ', '-')}@example.com"
    frappe.local.role_permissions = {}
    with patch("frappe.get_roles", return_value=[role, "All", "Guest"]):
        return get_role_permissions(doctype, user=user)


class TestPermissionRoles(FrappeTestCase):
    def tearDown(self):
        frappe.local.role_permissions = {}

    def test_every_crm_rule_names_a_role_a_profile_gives(self):
        """A rule for a role no profile gives grants nothing, and looks as if it did."""
        given = _roles_in_profiles()
        for doctype in _crm_doctypes():
            for role in frappe.get_all("DocPerm", filters={"parent": doctype}, pluck="role"):
                self.assertIn(role, given, f"{doctype}: no role profile gives {role!r}")

    def test_sales_read_packages_and_do_not_change_them(self):
        """Add New Project lists the packages (PackagesMultiSelect.tsx); only Admins manage them (/team/packages)."""
        if frappe.db.exists("Custom DocPerm", {"parent": PACKAGE}):
            # The CRM's own site still carries the desk override, which Frappe applies instead of the rules.
            self.skipTest("this site overrides CRM BOQ Package's rules (Custom DocPerm)")
        rights = _rights(PACKAGE, "CRM Sales User")
        self.assertTrue(rights.get("read"), rights)
        for ptype in CHANGE:
            self.assertFalse(rights.get(ptype), (ptype, rights))

    def test_estimations_and_admins_keep_managing_packages(self):
        for role in ("CRM Estimations User", "Nirmaan Admin User"):
            rights = _rights(PACKAGE, role)
            for ptype in ("read", *CHANGE):
                self.assertTrue(rights.get(ptype), (role, ptype, rights))
