"""B1 (15 Dec 2026): System Manager is off the Estimations profiles and the CRM's tables, and the CRM still gives
Estimations everything its screens need through the CRM's own roles.

Runs on both sites. On Stack's site it also checks the two leaks B1 closed: an estimator reading Stack's tables, and
a Stack person who carries System Manager (HR, PMO, ...) reading the CRM's tables. All people here are made up
(`*@example.com`)."""

import unittest
from unittest.mock import patch

import frappe
from frappe.core.doctype.user.user import User
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.api.record_history import get_record_history
from nirmaan_crm.api.users.update_crm_member_profile import update_crm_member_profile
from nirmaan_crm.nirmaan_crm.permissions import get_boq_permission_query_conditions
from nirmaan_crm.patches.v0_0 import remove_system_manager_from_estimations as patch_module
from nirmaan_crm.roles import sees_all_crm_records
from nirmaan_crm.site import on_stack_site

SM = "System Manager"
EST_PROFILE = "CRM Estimations User Profile"
LEAD_PROFILE = "CRM Estimations Lead Profile"
SALES_PROFILE = "CRM Sales User Profile"
ADMIN_PROFILE = "Nirmaan Admin User Profile"
EST = "nosm-est@example.com"
LEAD = "nosm-lead@example.com"
SALES = "nosm-sales@example.com"
STACK_HR = "nosm-stack-hr@example.com"
PEOPLE = (EST, LEAD, SALES, STACK_HR)
HR_PROFILE = "Nirmaan HR Executive Profile"  # a Stack profile that carries System Manager


def _crm_doctypes():
    modules = frappe.get_all("Module Def", filters={"app_name": "nirmaan_crm"}, pluck="name")
    return frappe.get_all("DocType", filters={"module": ["in", modules], "istable": 0}, pluck="name")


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


def _make_person(email, crm_profile=None, stack_profile=None):
    """A person with a CRM role (and on Stack's site optionally a Stack role), made the way each site makes people."""
    first = email.split("@")[0]
    if on_stack_site():
        from nirmaan_stack.api.users import create_user

        create_user(first_name=first, last_name="Test", email=email, crm_profile=crm_profile,
                    role_profile_name=stack_profile)
        return
    frappe.get_doc({"doctype": "User", "email": email, "first_name": first, "send_welcome_email": 0,
                    "role_profile_name": crm_profile}).insert(ignore_permissions=True)
    frappe.get_doc({"doctype": "CRM Users", "email": email, "first_name": first,
                    "nirmaan_role_name": crm_profile}).insert(ignore_permissions=True)


@patch.object(User, "send_welcome_mail_to_user", lambda self: None)
class TestNoSystemManager(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        for email in PEOPLE:
            _remove(email)
        with patch.object(User, "send_welcome_mail_to_user", lambda self: None):
            _make_person(EST, EST_PROFILE)
            _make_person(LEAD, LEAD_PROFILE)
            _make_person(SALES, SALES_PROFILE)
            if on_stack_site():
                _make_person(STACK_HR, stack_profile=HR_PROFILE)
        frappe.db.commit()
        cls.a_project = frappe.db.get_value("CRM BOQ", {}, "name")

    @classmethod
    def tearDownClass(cls):
        for email in PEOPLE:
            _remove(email)
        super().tearDownClass()

    def tearDown(self):
        frappe.set_user("Administrator")

    # ---------------------------------------------------------------- the profiles and the tables
    def test_neither_estimations_profile_carries_system_manager(self):
        for profile in (EST_PROFILE, LEAD_PROFILE):
            roles = set(frappe.get_all("Has Role", {"parenttype": "Role Profile", "parent": profile}, pluck="role"))
            self.assertNotIn(SM, roles, profile)
            self.assertIn("CRM Estimations User", roles, profile)

    def test_the_crm_admin_profile_keeps_it(self):
        # Decided 15 Dec 2026: Admins are trusted and may use Desk on the CRM's own site.
        roles = set(frappe.get_all("Has Role", {"parenttype": "Role Profile", "parent": ADMIN_PROFILE}, pluck="role"))
        self.assertIn(SM, roles)

    def test_no_crm_table_grants_system_manager(self):
        for doctype in _crm_doctypes():
            for perm_table in ("DocPerm", "Custom DocPerm"):
                self.assertFalse(frappe.db.exists(perm_table, {"parent": doctype, "role": SM}),
                                 f"{perm_table} on {doctype}")

    def test_estimations_and_admin_reach_packages_through_their_own_roles(self):
        rights = {r.role for r in frappe.get_meta("CRM BOQ Package").permissions if r.read and r.write}
        self.assertTrue({"CRM Estimations User", "Nirmaan Admin User"} <= rights, rights)
        for user in (EST, LEAD):
            self.assertTrue(frappe.has_permission("CRM BOQ Package", "write", user=user), user)

    # ---------------------------------------------------------------- what an estimator holds and sees
    def test_an_estimator_holds_no_system_manager(self):
        for user in (EST, LEAD):
            self.assertNotIn(SM, frappe.get_roles(user), user)

    def test_estimations_see_every_project_and_sales_only_their_own(self):
        for user in (EST, LEAD):
            self.assertTrue(sees_all_crm_records(user), user)
            self.assertIsNone(get_boq_permission_query_conditions(user), user)
        self.assertFalse(sees_all_crm_records(SALES))
        self.assertIn(SALES, get_boq_permission_query_conditions(SALES))

    def test_estimations_read_a_projects_history_and_sales_do_not(self):
        if not self.a_project:
            self.skipTest("no CRM project on this site")
        frappe.set_user(EST)
        rows = get_record_history("CRM BOQ", [self.a_project])
        self.assertIsInstance(rows, list)
        self.assertTrue(all(row.docname == self.a_project for row in rows))
        frappe.set_user(SALES)
        with self.assertRaises(frappe.PermissionError):
            get_record_history("CRM BOQ", [self.a_project])

    def test_history_is_kept_to_the_projects_records(self):
        frappe.set_user(EST)
        with self.assertRaises(frappe.PermissionError):
            get_record_history("User", ["Administrator"])

    def test_an_estimator_cannot_change_team_members(self):
        # Was let in through System Manager: an estimator could make anyone, themselves included, an Admin.
        frappe.set_user(EST)
        with self.assertRaises(frappe.PermissionError):
            update_crm_member_profile(user_id=SALES, first_name="nosm-sales", last_name="Test", mobile_no="",
                                      role_profile_name=ADMIN_PROFILE)
        frappe.set_user("Administrator")
        self.assertNotIn("Nirmaan Admin User", frappe.get_roles(SALES))

    def test_an_estimator_cannot_read_system_tables(self):
        for doctype in ("Role", "Error Log", "System Settings"):
            self.assertFalse(frappe.has_permission(doctype, "read", user=EST), doctype)

    # ---------------------------------------------------------------- Stack's site: both leaks closed
    def test_on_stacks_site_an_estimator_cannot_reach_stacks_tables(self):
        if not on_stack_site():
            self.skipTest("Stack's tables exist only on Stack's site")
        for doctype in ("Projects", "Procurement Orders", "Project Payments", "Vendors", "Nirmaan Users"):
            for ptype in ("read", "write", "delete"):
                self.assertFalse(frappe.has_permission(doctype, ptype, user=EST), f"{doctype} {ptype}")

    def test_on_stacks_site_a_stack_person_with_system_manager_cannot_reach_crm_tables(self):
        if not on_stack_site():
            self.skipTest("Stack's people exist only on Stack's site")
        self.assertIn(SM, frappe.get_roles(STACK_HR), "the Stack HR profile carries System Manager")
        for doctype in ("CRM Company", "CRM Contacts", "CRM BOQ", "CRM Task", "CRM Project Estimation"):
            self.assertFalse(frappe.has_permission(doctype, "read", user=STACK_HR), doctype)

    # ---------------------------------------------------------------- the patch
    def test_the_patch_takes_system_manager_off_the_profile_the_overrides_and_the_logins(self):
        package = "CRM BOQ Package"
        had_custom = bool(frappe.db.exists("Custom DocPerm", {"parent": package}))
        profile = frappe.get_doc("Role Profile", EST_PROFILE)
        try:
            # Put back what live had before B1.
            profile.append("roles", {"role": SM})
            profile.save(ignore_permissions=True)
            frappe.get_doc({"doctype": "Custom DocPerm", "parent": package, "parenttype": "DocType",
                            "parentfield": "permissions", "role": SM, "permlevel": 0, "read": 1, "write": 1,
                            }).insert(ignore_permissions=True)
            frappe.get_doc("User", EST).add_roles(SM)
            self.assertIn(SM, frappe.get_roles(EST))

            patch_module.execute()
            patch_module.execute()  # running it again changes nothing

            self.assertNotIn(SM, frappe.get_all("Has Role", {"parenttype": "Role Profile", "parent": EST_PROFILE},
                                                pluck="role"))
            self.assertFalse(frappe.db.exists("Custom DocPerm", {"parent": package, "role": SM}))
            custom_roles = set(frappe.get_all("Custom DocPerm", {"parent": package}, pluck="role"))
            self.assertTrue({"CRM Estimations User", "Nirmaan Admin User"} <= custom_roles, custom_roles)
            frappe.clear_cache(user=EST)
            self.assertNotIn(SM, frappe.get_roles(EST))
            self.assertTrue(frappe.has_permission(package, "write", user=EST))
        finally:
            if not had_custom:
                frappe.db.delete("Custom DocPerm", {"parent": package})
                frappe.clear_cache(doctype=package)
            frappe.db.commit()

    def test_the_patch_leaves_system_manager_that_comes_from_a_stack_profile(self):
        if not on_stack_site():
            self.skipTest("only on Stack's site does a person hold a Stack profile beside a CRM role")
        hr_with_crm = "nosm-hr-est@example.com"
        _remove(hr_with_crm)
        try:
            with patch.object(User, "send_welcome_mail_to_user", lambda self: None):
                _make_person(hr_with_crm, EST_PROFILE, stack_profile=HR_PROFILE)
            patch_module.execute()
            frappe.clear_cache(user=hr_with_crm)
            self.assertIn(SM, frappe.get_roles(hr_with_crm))
        finally:
            _remove(hr_with_crm)


if __name__ == "__main__":
    unittest.main()
