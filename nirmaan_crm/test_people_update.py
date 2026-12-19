"""B3 (16 Dec 2026): the role service saves a person's login only when their CRM Role really changes.

On Stack's site, adding a person creates their login, and Stack then creates their Nirmaan Users record. The CRM's
hook on that record (`role_service.on_people_update`) used Frappe's `has_value_changed`, which says "changed" for
every new record, so it saved the login a second time behind the caller's back. Code that created a login and then
saved the same copy again (`user.insert()` then `user.add_roles(...)`, as Stack's own tests do) got
"Document has been modified after you have opened it".

Now the hook compares the CRM Role before and after (a new record counts as "none before"; empty and blank count as
the same). These tests cover adding, editing, giving, changing and clearing a CRM Role, a record created already
holding one, and a record with no login. The value tests run on both sites; the rest need Stack's site.
All people here are made up (`*@example.com`)."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.core.doctype.user.user import User
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.role_service import crm_only_roles, crm_role_changed, on_people_update
from nirmaan_crm.site import on_stack_site

SALES_PROFILE = "CRM Sales User Profile"
EST_PROFILE = "CRM Estimations User Profile"
STACK_PROFILE = "Nirmaan Project Lead Profile"
STACK_ROLE = "Nirmaan Project Lead"


def _record(now, before="new"):
    """A stand-in Nirmaan Users record: its CRM Role now, and before this save ("new" = no earlier version)."""
    previous = None if before == "new" else SimpleNamespace(get=lambda f: before if f == "crm_profile" else None)
    return SimpleNamespace(name="nobody@example.com", get=lambda f: now if f == "crm_profile" else None,
                           get_doc_before_save=lambda: previous)


def _email():
    return f"b3-{frappe.generate_hash(length=8)}@example.com"


def _roles(email):
    frappe.clear_cache(user=email)
    return set(frappe.get_roles(email)) - {"All", "Guest"}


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


def _login_saves(email, action):
    """How many times the CRM's hook saves `email`'s login while `action` runs."""
    calls = []
    original = User.save

    def counting_save(self, *args, **kwargs):
        if self.name == email:
            calls.append(1)
        return original(self, *args, **kwargs)

    with patch.object(User, "save", counting_save):
        action()
    return len(calls)


class TestCrmRoleChanged(FrappeTestCase):
    """The decision itself, on stand-in records: runs on both sites."""

    def test_a_new_record_with_no_crm_role_is_no_change(self):
        self.assertFalse(crm_role_changed(_record(None)))
        self.assertFalse(crm_role_changed(_record("")))

    def test_a_new_record_created_with_a_crm_role_is_a_change(self):
        self.assertTrue(crm_role_changed(_record(SALES_PROFILE)))

    def test_empty_and_blank_are_the_same(self):
        self.assertFalse(crm_role_changed(_record("", before=None)))
        self.assertFalse(crm_role_changed(_record(None, before="")))
        self.assertFalse(crm_role_changed(_record(None, before=None)))

    def test_an_unchanged_crm_role_is_no_change(self):
        self.assertFalse(crm_role_changed(_record(SALES_PROFILE, before=SALES_PROFILE)))

    def test_giving_changing_and_clearing_are_changes(self):
        self.assertTrue(crm_role_changed(_record(SALES_PROFILE, before=None)))
        self.assertTrue(crm_role_changed(_record(EST_PROFILE, before=SALES_PROFILE)))
        self.assertTrue(crm_role_changed(_record(None, before=SALES_PROFILE)))
        self.assertTrue(crm_role_changed(_record("", before=SALES_PROFILE)))

    def test_a_record_with_no_login_is_left_alone(self):
        # The record's name is not a login: no save and no error, even though the CRM Role changed.
        with patch.object(User, "save", side_effect=AssertionError("a login was saved")):
            on_people_update(_record(SALES_PROFILE, before=None))


@patch.object(User, "send_welcome_mail_to_user", lambda self: None)
class TestPeopleUpdateOnStack(FrappeTestCase):
    """What a person's login sees on Stack's site."""

    def setUp(self):
        if not on_stack_site():
            self.skipTest("Nirmaan Users and Stack's people screens exist only on Stack's site")
        frappe.set_user("Administrator")
        self.made = []

    def tearDown(self):
        for email in self.made:
            _remove(email)

    def _new_email(self):
        email = _email()
        self.made.append(email)
        return email

    def _add(self, email, stack_profile=STACK_PROFILE, crm_profile=None):
        """Add a person the way Stack's Add person screen does."""
        from nirmaan_stack.api.users import create_user

        create_user(first_name="B3", last_name="Test", email=email, role_profile_name=stack_profile,
                    crm_profile=crm_profile)

    def _set_crm_role(self, email, profile):
        person = frappe.get_doc("Nirmaan Users", email)
        person.crm_profile = profile
        person.save(ignore_permissions=True)

    # -------------------------------------------------------------------- adding a person (the bug itself)
    def test_creating_a_login_then_saving_the_same_copy_again_works(self):
        # The shape of Stack's own tests (test_work_order_invoice_permissions.setUpClass), which failed on B3.
        email = self._new_email()
        user = frappe.new_doc("User")
        user.update({"email": email, "first_name": "B3", "send_welcome_email": 0})
        user.flags.no_welcome_mail = True
        user.insert(ignore_permissions=True)
        self.assertTrue(frappe.db.exists("Nirmaan Users", email), "Stack makes the people record")
        self.assertEqual(str(user.modified), str(frappe.db.get_value("User", email, "modified")),
                         "nobody else saved the login after it was created")
        user.add_roles(STACK_ROLE)  # raised TimestampMismatchError before the fix
        self.assertIn(STACK_ROLE, _roles(email))

    def test_adding_a_stack_person_does_not_save_their_login_again(self):
        email = self._new_email()
        # Creating the login is an insert, not a save; before the fix the CRM's hook added one save here.
        self.assertEqual(_login_saves(email, lambda: self._add(email)), 0, "no save after the login is created")
        self.assertEqual(frappe.db.count("Version", {"ref_doctype": "User", "docname": email}), 0,
                         "no hidden second save in the login's history")

    def test_adding_a_person_with_a_crm_role_gives_the_crm_roles(self):
        # Stack sets the CRM Role on a second save of the people record: that is a real change, so it still acts.
        email = self._new_email()
        self._add(email, stack_profile=None, crm_profile=SALES_PROFILE)
        self.assertIn("CRM Sales User", _roles(email))

    # -------------------------------------------------------------------- editing a person
    def test_editing_other_fields_does_not_save_the_login(self):
        email = self._new_email()
        self._add(email)
        person = frappe.get_doc("Nirmaan Users", email)
        person.last_name = "Edited"
        with patch.object(User, "save", side_effect=AssertionError("the CRM hook saved the login")):
            person.save(ignore_permissions=True)

    def test_setting_a_blank_crm_role_on_a_person_with_none_does_not_save_the_login(self):
        email = self._new_email()
        self._add(email)
        person = frappe.get_doc("Nirmaan Users", email)
        person.crm_profile = ""
        with patch.object(User, "save", side_effect=AssertionError("the CRM hook saved the login")):
            person.save(ignore_permissions=True)

    # -------------------------------------------------------------------- giving, changing, clearing
    def test_giving_a_crm_role_reaches_the_login_at_once_with_one_save(self):
        email = self._new_email()
        self._add(email)
        saves = _login_saves(email, lambda: self._set_crm_role(email, SALES_PROFILE))
        self.assertEqual(saves, 1, "one save of the login, and no loop through Stack's hooks")
        self.assertIn("CRM Sales User", _roles(email))
        self.assertIn(STACK_ROLE, _roles(email), "the Stack role stays")

    def test_changing_the_crm_role_swaps_the_crm_roles(self):
        email = self._new_email()
        self._add(email, stack_profile=None, crm_profile=SALES_PROFILE)
        self._set_crm_role(email, EST_PROFILE)
        roles = _roles(email)
        self.assertIn("CRM Estimations User", roles)
        self.assertNotIn("CRM Sales User", roles)

    def test_clearing_the_crm_role_takes_the_crm_roles_off(self):
        email = self._new_email()
        self._add(email, stack_profile=None, crm_profile=SALES_PROFILE)
        self._set_crm_role(email, None)
        self.assertFalse(crm_only_roles() & _roles(email), _roles(email))

    def test_saving_with_the_same_crm_role_does_not_save_the_login(self):
        email = self._new_email()
        self._add(email, stack_profile=None, crm_profile=SALES_PROFILE)
        person = frappe.get_doc("Nirmaan Users", email)
        person.crm_profile = SALES_PROFILE
        with patch.object(User, "save", side_effect=AssertionError("the CRM hook saved the login")):
            person.save(ignore_permissions=True)

    # -------------------------------------------------------------------- a record created holding a CRM Role
    def test_a_record_created_with_a_crm_role_gives_the_crm_roles(self):
        # Desk or an import can create the people record with the CRM Role already set (after the login exists).
        email = self._new_email()
        user = frappe.new_doc("User")
        user.update({"email": email, "first_name": "B3", "send_welcome_email": 0})
        user.flags.no_welcome_mail = True
        user.insert(ignore_permissions=True)
        frappe.delete_doc("Nirmaan Users", email, ignore_permissions=True, force=True)
        frappe.get_doc({"doctype": "Nirmaan Users", "email": email, "first_name": "B3",
                        "crm_profile": SALES_PROFILE}).insert(ignore_permissions=True)
        self.assertIn("CRM Sales User", _roles(email))


if __name__ == "__main__":
    unittest.main()
