"""Plan step 2.6: the /crm door (www/crm.py). Off on the CRM's own site; on Stack's site it sends a visitor who is
not signed in to Stack's sign-in, a person without CRM access to Stack's screens, and a signed-in CRM person away
from the CRM's sign-in page. All people here are made up (`*@example.com`)."""

from unittest.mock import patch

import unittest

import frappe
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.site import on_stack_site

from nirmaan_crm.roles import ADMIN_ROLE
from nirmaan_crm.www import crm as page

SALES_PROFILE = "CRM Sales User Profile"
SALES = "door-sales@example.com"
NO_ROLE = "door-norole@example.com"
NO_RECORD = "door-norecord@example.com"
ADMIN = "door-admin@example.com"
PEOPLE = (SALES, NO_ROLE, NO_RECORD, ADMIN)


def _login(email, roles=()):
    if not frappe.db.exists("User", email):
        user = frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0],
                               "send_welcome_email": 0})
        user.insert(ignore_permissions=True)
    if roles:
        frappe.get_doc("User", email).add_roles(*roles)


def _crm_record(email, role):
    if not frappe.db.exists("CRM Users", email):
        frappe.get_doc({"doctype": "CRM Users", "email": email, "first_name": email.split("@")[0],
                        "nirmaan_role_name": role}).insert(ignore_permissions=True)


def _remove(email):
    for dt in ("CRM Users", "User"):
        if frappe.db.exists(dt, email):
            frappe.delete_doc(dt, email, ignore_permissions=True, force=True)


class TestCrmDoor(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        if on_stack_site():
            raise unittest.SkipTest("CRM-site test: its people are CRM Users records (Stack's site: test_on_stack_site)")
        super().setUpClass()
        frappe.set_user("Administrator")
        _crm_record(SALES, SALES_PROFILE)
        _login(SALES)
        _crm_record(NO_ROLE, None)
        _login(NO_ROLE)
        _login(NO_RECORD)
        _login(ADMIN, roles=(ADMIN_ROLE,))
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.set_user("Administrator")
        for email in PEOPLE:
            _remove(email)
        frappe.db.commit()
        super().tearDownClass()

    def test_on_the_crms_own_site_the_door_is_open_to_everyone(self):
        for user in ("Guest", NO_RECORD, NO_ROLE, SALES):
            for path in ("/crm", "/crm/login", "/crm/boqs"):
                with self.subTest(user=user, path=path):
                    self.assertIsNone(page.door(user, path, on_stack=False))

    def test_on_stacks_site_a_visitor_signs_in_on_stack(self):
        for path in ("/crm", "/crm/login", "/crm/forgot-password", "/crm/boqs"):
            with self.subTest(path=path):
                self.assertEqual(page.door("Guest", path, on_stack=True), "/frontend/login")

    def test_on_stacks_site_a_person_without_crm_access_goes_to_stack(self):
        for user in (NO_RECORD, NO_ROLE):
            with self.subTest(user=user):
                self.assertEqual(page.door(user, "/crm/boqs", on_stack=True), "/frontend")

    def test_on_stacks_site_a_crm_person_opens_the_crm(self):
        for user in (SALES, ADMIN, "Administrator"):
            with self.subTest(user=user):
                self.assertIsNone(page.door(user, "/crm/boqs", on_stack=True))
                self.assertIsNone(page.door(user, "/crm", on_stack=True))

    def test_on_stacks_site_a_signed_in_crm_person_skips_the_sign_in_page(self):
        for path in ("/crm/login", "/crm/login/"):
            with self.subTest(path=path):
                self.assertEqual(page.door(SALES, path, on_stack=True), "/crm")

    def test_the_page_redirects_only_on_stacks_site(self):
        frappe.set_user("Guest")
        try:
            with patch.object(frappe, "get_installed_apps", return_value=["frappe", "nirmaan_crm"]):
                context = frappe._dict()
                page.get_context(context)
                self.assertEqual(context.on_stack, 0)
            with patch.object(frappe, "get_installed_apps", return_value=["frappe", "nirmaan_stack", "nirmaan_crm"]):
                with self.assertRaises(frappe.Redirect):
                    page.get_context(frappe._dict())
                self.assertEqual(frappe.local.flags.redirect_location, "/frontend/login")
        finally:
            frappe.local.flags.redirect_location = None
            frappe.set_user("Administrator")
