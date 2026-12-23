"""The CRM on Stack's site, for real (plan steps 2.4, 2.5, 2.6). Skipped unless Stack is installed on the site,
i.e. on the merge rehearsal site; the CRM's own site runs test_crm_door, test_role_service and test_people_sites.

People are made the way Stack's Users screen makes them (`nirmaan_stack.api.users.create_user`), as Administrator:
a CRM-only salesperson, a Stack-only Project Manager, and a Stack Admin. All made up (`*@example.com`).
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.core.doctype.user.user import User
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm import people, roles
from nirmaan_crm.role_service import crm_profile_roles
from nirmaan_crm.www import crm as page

SALES_PROFILE = "CRM Sales User Profile"
EST_PROFILE = "CRM Estimations User Profile"
PM_PROFILE = "Nirmaan Project Manager Profile"
STACK_ADMIN_PROFILE = "Nirmaan Admin Profile"
CRM_ONLY = "onstack-sales@example.com"
PM = "onstack-pm@example.com"
ADMIN = "onstack-admin@example.com"
PEOPLE = (CRM_ONLY, PM, ADMIN)


def _remove(email):
    frappe.db.rollback()
    frappe.set_user("Administrator")
    for dt in ("Nirmaan Users", "User"):
        try:
            if frappe.db.exists(dt, email):
                frappe.delete_doc(dt, email, ignore_permissions=True, force=True)
            frappe.db.commit()
        except Exception:  # noqa: BLE001 - clean-up of made-up people must not hide the test's own result
            frappe.db.rollback()


@patch.object(User, "send_welcome_mail_to_user", lambda self: None)
class TestTheCrmOnStacksSite(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from nirmaan_stack.api.users import create_user

        frappe.set_user("Administrator")
        for email in PEOPLE:
            _remove(email)
        with patch.object(User, "send_welcome_mail_to_user", lambda self: None):
            create_user(first_name="Onstack", last_name="Sales", email=CRM_ONLY, crm_profile=SALES_PROFILE)
            create_user(first_name="Onstack", last_name="Pm", email=PM, role_profile_name=PM_PROFILE)
            create_user(first_name="Onstack", last_name="Admin", email=ADMIN, role_profile_name=STACK_ADMIN_PROFILE)
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        for email in PEOPLE:
            _remove(email)
        super().tearDownClass()

    def tearDown(self):
        frappe.set_user("Administrator")

    # --------------------------------------------------------------- who is who (people.py, roles.py)
    def test_each_persons_crm_role(self):
        self.assertEqual(people.get_crm_role(CRM_ONLY), SALES_PROFILE)
        self.assertIsNone(people.get_crm_role(PM))
        self.assertEqual(people.get_crm_role(ADMIN), roles.ADMIN_PROFILE, "a Stack Admin is the CRM's Admin")

    def test_crm_access(self):
        self.assertTrue(people.has_crm_access(CRM_ONLY))
        self.assertFalse(people.has_crm_access(PM))
        self.assertTrue(people.has_crm_access(ADMIN))
        self.assertTrue(roles.is_admin(ADMIN))
        self.assertFalse(roles.is_admin(CRM_ONLY))

    # --------------------------------------------------------------------------- roles (role_service)
    def test_the_crm_only_person_holds_their_crm_profiles_roles_from_the_start(self):
        self.assertTrue(set(crm_profile_roles(SALES_PROFILE)) <= set(frappe.get_roles(CRM_ONLY)))

    def test_a_new_stack_admin_holds_the_crm_admin_roles_from_the_start(self):
        self.assertIn(roles.ADMIN_ROLE, frappe.get_roles(ADMIN), "the CRM's tables grant this role")

    def test_a_pm_holds_no_crm_role(self):
        crm_roles = {r for p in (SALES_PROFILE, EST_PROFILE, roles.ADMIN_PROFILE) for r in crm_profile_roles(p)}
        self.assertFalse((crm_roles - set(crm_profile_roles(PM_PROFILE))) & set(frappe.get_roles(PM)))

    def test_changing_the_crm_role_on_the_record_changes_the_logins_roles_at_once(self):
        """Stack saves only the Nirmaan Users record; the CRM's hook saves the login so the role service runs."""
        record = frappe.get_doc("Nirmaan Users", CRM_ONLY)
        record.crm_profile = EST_PROFILE
        record.save(ignore_permissions=True)
        try:
            held = set(frappe.get_roles(CRM_ONLY))
            self.assertTrue(set(crm_profile_roles(EST_PROFILE)) <= held)
            self.assertFalse((set(crm_profile_roles(SALES_PROFILE)) - set(crm_profile_roles(EST_PROFILE))) & held)
        finally:
            record.reload()
            record.crm_profile = SALES_PROFILE
            record.save(ignore_permissions=True)
            frappe.db.commit()

    # ------------------------------------------------------------------------------- the /crm door
    def test_the_door(self):
        self.assertIsNone(page.door(CRM_ONLY, "/crm/boqs"))
        self.assertIsNone(page.door(ADMIN, "/crm/boqs"))
        self.assertEqual(page.door(PM, "/crm/boqs"), "/frontend")
        self.assertEqual(page.door("Guest", "/crm"), "/frontend/login")
        self.assertEqual(page.door(CRM_ONLY, "/crm/login"), "/crm")
        self.assertEqual(page.door(CRM_ONLY, "/crm/login/"), "/crm")

    def test_the_page_sends_a_visitor_to_stacks_sign_in(self):
        frappe.set_user("Guest")
        try:
            with self.assertRaises(frappe.Redirect):
                page.get_context(frappe._dict())
            self.assertEqual(frappe.local.flags.redirect_location, "/frontend/login")
        finally:
            frappe.local.flags.redirect_location = None
            frappe.set_user("Administrator")

    # ------------------------------------------------------------------- what the screens are given
    def test_the_screens_list_crm_people_only_with_admin_as_the_crms_admin(self):
        frappe.set_user(CRM_ONLY)
        rows = people.get_crm_people(fields='["name", "full_name", "nirmaan_role_name"]')
        by_name = {r["name"]: r for r in rows}
        self.assertIn(CRM_ONLY, by_name)
        self.assertNotIn(PM, by_name, "a Stack-only person is not a CRM person")
        self.assertEqual(by_name[ADMIN]["nirmaan_role_name"], roles.ADMIN_PROFILE)
        sales = people.get_crm_people(filters=f'[["nirmaan_role_name", "in", ["{SALES_PROFILE}", "{roles.ADMIN_PROFILE}"]]]')
        self.assertIn(ADMIN, {r["name"] for r in sales}, "Admins still appear where the screens list Admins")

    def test_the_screens_get_only_safe_fields(self):
        frappe.set_user(CRM_ONLY)
        record = people.get_crm_person(CRM_ONLY)
        self.assertEqual(set(record), set(people.PERSON_FIELDS))
        self.assertEqual(record["nirmaan_role_name"], SALES_PROFILE)

    def test_a_stack_only_person_gets_no_crm_people(self):
        frappe.set_user(PM)
        with self.assertRaises(frappe.PermissionError):
            people.get_crm_people(fields='["name"]')

    def test_a_crm_only_person_cannot_read_stacks_people_table_directly(self):
        """Why the screens go through the server: the table itself stays closed to CRM people."""
        self.assertFalse(frappe.has_permission("Nirmaan Users", "read", user=CRM_ONLY))
