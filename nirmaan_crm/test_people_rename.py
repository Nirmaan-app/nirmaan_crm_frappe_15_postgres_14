"""B10 (17 Dec 2026): renaming a person's email on Stack's site keeps their CRM work theirs.

After the merge, Stack's "Rename email" (`nirmaan_stack.api.users.rename_user_email`, Admin only) reaches CRM people.
Frappe's rename updates real links to the login and every `owner` / `modified_by`, but the CRM keeps a record's
salesperson and estimations person as plain email text (`assigned_sales`, `assigned_estimations`). Those kept the old
address, and a Sales person sees only projects and tasks whose `assigned_sales` is their own email
(`nirmaan_crm.permissions`), so their work vanished from their view.

Now the CRM moves its own email fields to the new address when a login is renamed on Stack's site. On the CRM's own
site nothing changes (the CRM has no rename of its own). All people and records here are made up
(`*@example.com`, "Rename Test ...")."""

import unittest
from unittest.mock import patch

import frappe
from frappe.core.doctype.user.user import User
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.companies import COMPANY_DOCTYPE
from nirmaan_crm.people import PERSON_EMAIL_FIELDS

OLD = "rename-test-old@example.com"
NEW = "rename-test-new@example.com"
OTHER = "rename-test-other@example.com"
ADMIN = "rename-test-admin@example.com"
# Companies are Customers rows since the company merge: named by their sales reference name, found by it (their ID is
# a CUST number given at insert).
COMPANY = "Rename Test Company"
OTHER_COMPANY = "Rename Test Other Company"


def _company_id(sales_reference_name):
    return frappe.db.get_value(COMPANY_DOCTYPE, {"sales_reference_name": sales_reference_name}, "name")
PROJECT = "Rename Test Project"
CONTACT = "rename-test-contact@example.com"


def _remove_everything():
    frappe.db.rollback()
    frappe.set_user("Administrator")
    frappe.db.delete("CRM Task", {"title": ["like", "Rename Test%"]})
    frappe.db.delete("CRM BOQ", {"boq_name": PROJECT})
    frappe.db.delete("CRM Contacts", {"name": CONTACT})
    frappe.db.delete(COMPANY_DOCTYPE, {"sales_reference_name": ["in", [COMPANY, OTHER_COMPANY]]})
    frappe.db.commit()
    for email in (OLD, NEW, OTHER, ADMIN):
        for dt in ("Nirmaan Users", "User"):
            try:
                if frappe.db.exists("DocType", dt) and frappe.db.exists(dt, email):
                    frappe.delete_doc(dt, email, ignore_permissions=True, force=True)
                frappe.db.commit()
            except Exception:  # noqa: BLE001 - clean-up of made-up people must not hide the test's own result
                frappe.db.rollback()


@patch.object(User, "send_welcome_mail_to_user", lambda self: None)
class TestRenameKeepsCrmWork(FrappeTestCase):
    def setUp(self):
        from nirmaan_stack.api.users import create_user

        _remove_everything()
        self.addCleanup(_remove_everything)
        frappe.set_user("Administrator")
        create_user(first_name="Rename", last_name="Old", email=OLD, crm_profile="CRM Sales User Profile")
        create_user(first_name="Rename", last_name="Other", email=OTHER, crm_profile="CRM Sales User Profile")
        create_user(first_name="Rename", last_name="Admin", email=ADMIN, role_profile_name="Nirmaan Admin Profile")
        self.company = frappe.get_doc({"doctype": COMPANY_DOCTYPE, "sales_reference_name": COMPANY,
                                       "assigned_sales": OLD}).insert(ignore_permissions=True).name
        self.other_company = frappe.get_doc({"doctype": COMPANY_DOCTYPE, "sales_reference_name": OTHER_COMPANY,
                                             "assigned_sales": OTHER}).insert(ignore_permissions=True).name
        frappe.get_doc({"doctype": "CRM Contacts", "email": CONTACT, "first_name": "Rename", "company": self.company,
                        "assigned_sales": OLD}).insert(ignore_permissions=True)
        self.project = frappe.get_doc({"doctype": "CRM BOQ", "boq_name": PROJECT, "company": self.company,
                                       "city": "Bengaluru", "assigned_sales": OLD,
                                       "assigned_estimations": OLD}).insert(ignore_permissions=True).name
        self.task = frappe.get_doc({"doctype": "CRM Task", "title": "Rename Test Task", "company": self.company,
                                    "assigned_sales": OLD}).insert(ignore_permissions=True).name
        frappe.db.commit()

    def _rename(self):
        from nirmaan_stack.api.users import rename_user_email

        frappe.set_user(ADMIN)
        result = rename_user_email(OLD, NEW)
        frappe.set_user("Administrator")
        self.assertTrue(result.get("success"), result)

    def test_every_crm_email_field_moves_to_the_new_address(self):
        self._rename()
        for doctype, field in PERSON_EMAIL_FIELDS:
            with self.subTest(field=f"{doctype}.{field}"):
                self.assertFalse(frappe.db.exists(doctype, {field: OLD}), "nothing keeps the old address")
        self.assertEqual(frappe.db.get_value(COMPANY_DOCTYPE, self.company, "assigned_sales"), NEW)
        self.assertEqual(frappe.db.get_value("CRM Contacts", CONTACT, "assigned_sales"), NEW)
        self.assertEqual(frappe.db.get_value("CRM BOQ", self.project, ["assigned_sales", "assigned_estimations"]),
                         (NEW, NEW))
        self.assertEqual(frappe.db.get_value("CRM Task", self.task, "assigned_sales"), NEW)

    def test_the_renamed_salesperson_still_sees_their_project_and_task(self):
        self._rename()
        frappe.set_user(NEW)
        self.assertTrue(frappe.get_list("CRM BOQ", filters={"name": self.project}, pluck="name"))
        self.assertTrue(frappe.get_list("CRM Task", filters={"name": self.task}, pluck="name"))

    def test_other_peoples_records_are_left_alone(self):
        self._rename()
        self.assertEqual(frappe.db.get_value(COMPANY_DOCTYPE, self.other_company, "assigned_sales"), OTHER)

    def test_the_fields_list_covers_every_crm_email_field(self):
        # A new plain-email person field on a CRM record must be added to PERSON_EMAIL_FIELDS, or a rename misses it.
        # The CRM's records are its own doctypes plus the companies on Customers.
        crm_doctypes = frappe.get_all("DocType", filters={"module": "Nirmaan CRM", "istable": 0}, pluck="name")
        found = set()
        for doctype in crm_doctypes + [COMPANY_DOCTYPE]:
            for df in frappe.get_meta(doctype).fields:
                if df.fieldtype == "Data" and df.fieldname.startswith("assigned_"):
                    found.add((doctype, df.fieldname))
        self.assertEqual(found, set(PERSON_EMAIL_FIELDS))


if __name__ == "__main__":
    unittest.main()
