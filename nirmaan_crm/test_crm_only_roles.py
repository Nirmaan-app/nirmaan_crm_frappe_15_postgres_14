"""B2 (15 Dec 2026): the role service takes off only the roles the CRM owns.

On Stack's site every Stack person has a people record (Nirmaan Users), so for any login with no role profile the role
service's clean-up ran. It took off every role a CRM profile gives, and System Manager was one of them (the CRM's
Admin profile gives it), so a login given System Manager by hand lost it on its next save. Now only roles that no
other profile gives are taken off. All people here are made up (`*@example.com`)."""

import unittest
from unittest.mock import patch

import frappe
from frappe.core.doctype.user.user import User
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.hooks import CRM_ROLE_PROFILES
from nirmaan_crm.role_service import all_crm_roles, crm_only_roles
from nirmaan_crm.site import on_stack_site

SM = "System Manager"
HAND_MADE = "crmonly-handmade@example.com"
CRM_ONLY = "crmonly-sales@example.com"
SALES_PROFILE = "CRM Sales User Profile"


def _roles(email):
    return set(frappe.get_roles(email)) - {"All", "Guest"}


def _remove(email):
    frappe.db.rollback()
    frappe.set_user("Administrator")
    for dt in ("Nirmaan Users", "CRM Users", "User"):
        try:
            if frappe.db.exists("DocType", dt) and frappe.db.exists(dt, email):
                frappe.delete_doc(dt, email, ignore_permissions=True, force=True)
            frappe.db.commit()
        except Exception:  # noqa: BLE001 - clean-up of made-up people must not hide the test's own result
            frappe.db.rollback()


class TestCrmOnlyRoles(FrappeTestCase):
    def tearDown(self):
        for email in (HAND_MADE, CRM_ONLY):
            _remove(email)

    def test_the_crm_owns_no_role_another_profile_gives(self):
        others = set(frappe.get_all("Has Role", filters={"parenttype": "Role Profile",
                                                         "parent": ["not in", CRM_ROLE_PROFILES]}, pluck="role"))
        self.assertFalse(crm_only_roles() & others)
        self.assertTrue(crm_only_roles() <= all_crm_roles())
        self.assertTrue({"CRM Sales User", "CRM Estimations User"} <= crm_only_roles())

    def test_on_stacks_site_system_manager_is_not_the_crms(self):
        if not on_stack_site():
            self.skipTest("on the CRM's own site no other profile gives System Manager")
        self.assertIn(SM, all_crm_roles(), "the CRM Admin profile still gives it (decided 15 Dec 2026)")
        self.assertNotIn(SM, crm_only_roles())

    def test_on_stacks_site_a_login_given_roles_by_hand_keeps_them(self):
        # The shape of Stack's own test people (TDS stakeholders, Reimbursements): no role profile, roles by hand.
        if not on_stack_site():
            self.skipTest("on the CRM's own site a login with no profile has no people record")
        frappe.set_user("Administrator")
        frappe.get_doc({"doctype": "User", "email": HAND_MADE, "first_name": "Handmade",
                        "send_welcome_email": 0}).insert(ignore_permissions=True)
        self.assertTrue(frappe.db.exists("Nirmaan Users", HAND_MADE), "Stack gives every login a people record")
        frappe.get_doc("User", HAND_MADE).add_roles(SM, "Nirmaan Project Lead")
        user = frappe.get_doc("User", HAND_MADE)
        user.last_name = "Saved Again"
        user.save(ignore_permissions=True)  # the save that used to take System Manager off
        self.assertTrue({SM, "Nirmaan Project Lead"} <= _roles(HAND_MADE), _roles(HAND_MADE))

    @patch.object(User, "send_welcome_mail_to_user", lambda self: None)
    def test_on_stacks_site_clearing_the_crm_role_still_takes_the_crm_roles_off(self):
        # What the clean-up is for: a CRM-only person whose CRM Role is cleared must not keep CRM access on the login.
        if not on_stack_site():
            self.skipTest("the CRM Role lives on Nirmaan Users only on Stack's site")
        from nirmaan_stack.api.users import create_user

        frappe.set_user("Administrator")
        create_user(first_name="Crmonly", last_name="Sales", email=CRM_ONLY, crm_profile=SALES_PROFILE)
        self.assertIn("CRM Sales User", _roles(CRM_ONLY))
        person = frappe.get_doc("Nirmaan Users", CRM_ONLY)
        person.crm_profile = None
        person.save(ignore_permissions=True)
        frappe.clear_cache(user=CRM_ONLY)
        self.assertFalse(crm_only_roles() & _roles(CRM_ONLY), _roles(CRM_ONLY))


if __name__ == "__main__":
    unittest.main()
