"""Plan step 2.5: the role service takes old CRM roles off a CRM-only person's login.

A login with no role profile is never cleared by Frappe, so after a designation change (Sales -> Estimations) it
would keep the old CRM role. The service removes the CRM roles the current CRM profile does not give, for a login
with no role profile and a CRM people record only; a login with a role profile, or with no CRM record (a service
account), is left as Frappe leaves it. All people here are made up (`*@example.com`)."""

import unittest

import frappe
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.site import on_stack_site

from nirmaan_crm.role_service import all_crm_roles, crm_profile_roles

SALES_PROFILE = "CRM Sales User Profile"
EST_PROFILE = "CRM Estimations User Profile"
CRM_ONLY = "roles-crmonly@example.com"
SERVICE = "roles-service@example.com"
WITH_PROFILE = "roles-profile@example.com"


def _roles(email):
    return set(frappe.get_roles(email)) - {"All", "Guest"}


def _remove(email):
    for dt in ("CRM Users", "User"):
        if frappe.db.exists(dt, email):
            frappe.delete_doc(dt, email, ignore_permissions=True, force=True)


class TestRoleService(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        if on_stack_site():
            raise unittest.SkipTest("CRM-site test: its people are CRM Users records (Stack's site: test_on_stack_site)")
        super().setUpClass()

    def setUp(self):
        frappe.set_user("Administrator")
        self.sales_roles, self.est_roles = set(crm_profile_roles(SALES_PROFILE)), set(crm_profile_roles(EST_PROFILE))
        self.assertTrue(self.sales_roles - self.est_roles, "the two profiles must differ for this test")

    def tearDown(self):
        frappe.set_user("Administrator")
        for email in (CRM_ONLY, SERVICE, WITH_PROFILE):
            _remove(email)
        frappe.db.commit()

    def _new_login(self, email, profile=None):
        frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0],
                        "send_welcome_email": 0, "role_profile_name": profile}).insert(ignore_permissions=True)

    def _crm_record(self, email, role):
        frappe.get_doc({"doctype": "CRM Users", "email": email, "first_name": email.split("@")[0],
                        "nirmaan_role_name": role}).insert(ignore_permissions=True)

    def test_a_crm_only_person_changing_designation_keeps_only_the_new_roles(self):
        self._crm_record(CRM_ONLY, SALES_PROFILE)
        self._new_login(CRM_ONLY)
        self.assertTrue(self.sales_roles <= _roles(CRM_ONLY), "created with the Sales roles")

        frappe.db.set_value("CRM Users", CRM_ONLY, "nirmaan_role_name", EST_PROFILE)
        frappe.get_doc("User", CRM_ONLY).save(ignore_permissions=True)

        roles = _roles(CRM_ONLY)
        self.assertTrue(self.est_roles <= roles, "has the Estimations roles")
        self.assertFalse((self.sales_roles - self.est_roles) & roles, "the Sales-only roles are gone")

    def test_a_crm_only_person_whose_crm_role_is_cleared_loses_every_crm_role(self):
        self._crm_record(CRM_ONLY, SALES_PROFILE)
        self._new_login(CRM_ONLY)
        frappe.db.set_value("CRM Users", CRM_ONLY, "nirmaan_role_name", None)
        frappe.get_doc("User", CRM_ONLY).save(ignore_permissions=True)
        self.assertFalse(all_crm_roles() & _roles(CRM_ONLY))

    def test_a_login_with_no_crm_record_keeps_roles_given_by_hand(self):
        """A service or integration account with no role profile: the service never takes its roles."""
        self._new_login(SERVICE)
        role = sorted(self.sales_roles)[0]
        frappe.get_doc("User", SERVICE).add_roles(role)
        frappe.get_doc("User", SERVICE).save(ignore_permissions=True)
        self.assertIn(role, _roles(SERVICE))

    def test_a_login_with_a_role_profile_is_left_to_frappe(self):
        """On the CRM's own site every person has a profile: their roles are the profile's, as before."""
        self._crm_record(WITH_PROFILE, SALES_PROFILE)
        self._new_login(WITH_PROFILE, SALES_PROFILE)
        frappe.get_doc("User", WITH_PROFILE).save(ignore_permissions=True)
        self.assertEqual(_roles(WITH_PROFILE), self.sales_roles)
