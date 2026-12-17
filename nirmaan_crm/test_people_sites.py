"""Plan step 2.4: the CRM reads people through one place (people.py) that knows which site it runs on.

On the CRM's own site everything reads CRM Users exactly as before; that part runs against the real tables here.
On Stack's site people come from Stack's Nirmaan Users. This site has no Nirmaan Users table, so the Stack part is
checked with Stack's rows and Stack's profile helpers stood in for; it runs for real on the merge rehearsal site
(QA_ENV=after). All people here are made up (`*@example.com`).
"""

import sys
import types
from unittest.mock import patch

import unittest

import frappe
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.site import on_stack_site

from nirmaan_crm import people, roles
from nirmaan_crm.roles import ADMIN_PROFILE

SALES_PROFILE = "CRM Sales User Profile"
EST_LEAD_PROFILE = "CRM Estimations Lead Profile"
STACK_ADMIN_PROFILE = "Nirmaan Admin Profile"
STACK_DEV_PROFILE = "Nirmaan Software Developer Profile"


def _fake_stack():
    """Stand-in for nirmaan_stack.services.role_profiles (Stack is not installed on this site)."""
    module = types.ModuleType("nirmaan_stack.services.role_profiles")
    module.is_admin_profile = lambda p: p == STACK_ADMIN_PROFILE
    module.is_developer_profile = lambda p: p == STACK_DEV_PROFILE
    return {"nirmaan_stack": types.ModuleType("nirmaan_stack"),
            "nirmaan_stack.services": types.ModuleType("nirmaan_stack.services"),
            "nirmaan_stack.services.role_profiles": module}


STACK_ROWS = [
    {"name": "s1@example.com", "email": "s1@example.com", "full_name": "Bela Sales", "first_name": "Bela",
     "last_name": "Sales", "mobile_no": "9000000001", "has_company": "true", people.ROLE_FIELD: SALES_PROFILE},
    {"name": "l1@example.com", "email": "l1@example.com", "full_name": "Asha Lead", "first_name": "Asha",
     "last_name": "Lead", "mobile_no": "9000000002", "has_company": "false", people.ROLE_FIELD: EST_LEAD_PROFILE},
    {"name": "a1@example.com", "email": "a1@example.com", "full_name": "Chand Admin", "first_name": "Chand",
     "last_name": "Admin", "mobile_no": None, "has_company": "false", people.ROLE_FIELD: ADMIN_PROFILE},
]


class TestOnTheCrmsOwnSite(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        if on_stack_site():
            raise unittest.SkipTest("CRM-site test: its people are CRM Users records (Stack's site: test_on_stack_site)")
        super().setUpClass()

    """Nothing changes on the CRM's own site: the same rows and records as before."""

    def setUp(self):
        frappe.set_user("Administrator")

    def test_lists_are_what_get_list_gives(self):
        filters = [[people.ROLE_FIELD, "in", [SALES_PROFILE, ADMIN_PROFILE]]]
        fields = ["name", "full_name", people.ROLE_FIELD]
        expected = frappe.get_list(people.PEOPLE_DOCTYPE, fields=fields, filters=filters, order_by="full_name asc")
        got = people.get_crm_people(fields=frappe.as_json(fields), filters=frappe.as_json(filters),
                                    order_by="full_name asc")
        self.assertEqual([dict(r) for r in got], [dict(r) for r in expected])

    def test_one_record_is_the_crm_users_record(self):
        name = frappe.get_all(people.PEOPLE_DOCTYPE, pluck="name", limit=1)
        if not name:
            self.skipTest("no CRM Users record on this site")
        record = people.get_crm_person(name[0])
        self.assertEqual(record["name"], name[0])
        self.assertIn(people.ROLE_FIELD, record)

    def test_admin_is_the_crm_admin_role_only(self):
        with patch.object(frappe, "get_roles", return_value=["Nirmaan Admin"]):
            self.assertFalse(roles.is_admin("x@example.com"), "Stack's role means nothing off Stack's site")
        with patch.object(frappe, "get_roles", return_value=[roles.ADMIN_ROLE]):
            self.assertTrue(roles.is_admin("x@example.com"))


class TestOnStacksSite(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.stack = patch("nirmaan_crm.people.on_stack_site", return_value=True)
        self.stack.start()
        self.rows = patch("nirmaan_crm.people._stack_people", return_value=[dict(r) for r in STACK_ROWS])
        self.rows.start()

    def tearDown(self):
        patch.stopall()

    def test_a_stack_admin_or_developer_is_the_crms_admin(self):
        with patch.dict(sys.modules, _fake_stack()):
            self.assertEqual(people._stack_crm_role(STACK_ADMIN_PROFILE, None), ADMIN_PROFILE)
            self.assertEqual(people._stack_crm_role(STACK_DEV_PROFILE, None), ADMIN_PROFILE)
            self.assertEqual(people._stack_crm_role("Nirmaan Project Manager Profile", None), None)
            self.assertEqual(people._stack_crm_role("Nirmaan Project Manager Profile", SALES_PROFILE), SALES_PROFILE)

    def test_filters_as_the_screens_and_reports_send_them(self):
        by_list = people.stack_people(["name"], [[people.ROLE_FIELD, "in", [SALES_PROFILE, ADMIN_PROFILE]]])
        self.assertEqual({r.name for r in by_list}, {"s1@example.com", "a1@example.com"})
        by_dict = people.stack_people(["email"], {people.ROLE_FIELD: EST_LEAD_PROFILE})
        self.assertEqual([r.email for r in by_dict], ["l1@example.com"])
        by_email = people.stack_people(["full_name"], [["email", "in", ["s1@example.com"]]])
        self.assertEqual([r.full_name for r in by_email], ["Bela Sales"])
        four_part = people.stack_people(["name"], [["CRM Users", people.ROLE_FIELD, "=", SALES_PROFILE]])
        self.assertEqual([r.name for r in four_part], ["s1@example.com"])

    def test_sorted_cut_and_only_the_fields_asked_for(self):
        rows = people.stack_people(["full_name"], None, "full_name desc", 2)
        self.assertEqual([r.full_name for r in rows], ["Chand Admin", "Bela Sales"])
        self.assertEqual(set(rows[0]), {"full_name"})

    def test_a_limit_of_zero_means_every_person_even_as_text(self):
        """The screens send limit=0 ("every row") as text over HTTP; it once cut the list to nothing."""
        for limit in (0, "0", None, ""):
            with self.subTest(limit=limit):
                self.assertEqual(len(people.stack_people(["name"], None, None, limit)), 3)
        self.assertEqual(len(people.stack_people(["name"], None, None, "2")), 2)

    def test_no_other_stack_field_can_be_asked_for_or_filtered_on(self):
        with self.assertRaises(frappe.ValidationError):
            people.stack_people(["name", "payee"])
        with self.assertRaises(frappe.ValidationError):
            people.stack_people(["name"], [["department", "=", "Sales"]])

    def test_the_screens_list_needs_crm_access(self):
        with patch("nirmaan_crm.people.has_crm_access", return_value=False):
            with self.assertRaises(frappe.PermissionError):
                people.get_crm_people(fields='["name"]')
        with patch("nirmaan_crm.people.has_crm_access", return_value=True):
            self.assertEqual(len(people.get_crm_people(fields='["name"]')), 3)

    def test_reports_get_the_same_rows(self):
        rows = people.list_crm_people(filters={people.ROLE_FIELD: SALES_PROFILE}, fields=["name", "full_name", "email"])
        self.assertEqual([r.email for r in rows], ["s1@example.com"])

    def test_the_crms_admin_profile_is_never_given_as_a_crm_role(self):
        with self.assertRaises(frappe.ValidationError):
            people.set_crm_role(frappe._dict(), ADMIN_PROFILE)

    def test_admin_also_means_stacks_admin_role(self):
        with patch("nirmaan_crm.roles.on_stack_site", return_value=True):
            with patch.object(frappe, "get_roles", return_value=["Nirmaan Admin"]):
                self.assertTrue(roles.is_admin("x@example.com"))
