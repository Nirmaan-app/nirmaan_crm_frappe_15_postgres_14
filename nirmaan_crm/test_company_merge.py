"""Company merge (CRM Company + Stack Customers, one table): the CRM's server side.

After the merge the CRM's companies are Stack's `Customers` rows (CUST-####). The CRM keeps its own rules on them
through doc_events in this app's hooks.py (plan decision 22): auto-assign the salesperson on create, hand records
over when the salesperson changes, and write the meeting date directly. The duplicate check lives in Stack, not here.

Each test names its ID in the "Company merge test plan" doc and the plan decision it guards. Tests marked
`@expectedFailure` describe behaviour not built yet; when it is built they report "unexpected success" (the run
fails) and the marker is removed. Tests without it hold today and after the merge.

The hook functions are found through `frappe.get_hooks("doc_events")["Customers"]`, so the tests do not depend on
which module the build puts them in. Runs on Stack's site (both apps installed). People and companies are made up
(`*@example.com`, "TESTCRMMERGE ...").

    bench --site <stack site> run-tests --module nirmaan_crm.test_company_merge
"""

import re
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.people import PERSON_EMAIL_FIELDS

PREFIX = "TESTCRMMERGE"
CUSTOMERS = "Customers"
SALES_A = "company-merge-sales-a@example.com"
SALES_B = "company-merge-sales-b@example.com"
CRM_RECORDS = ("CRM BOQ", "CRM Task", "CRM Contacts")
APP_ROOT = Path(__file__).resolve().parent.parent  # apps/nirmaan_crm


def _customers_hooks(event):
	"""The CRM's doc_events functions for Customers on `event` (empty until the merge adds them)."""
	paths = frappe.get_hooks("doc_events", app_name="nirmaan_crm").get(CUSTOMERS, {}).get(event, [])
	return [frappe.get_attr(p) for p in (paths if isinstance(paths, list) else [paths])]


def _raw(doctype, name=None, **fields):
	"""Insert a row with only the given fields, skipping every hook and validation."""
	doc = frappe.new_doc(doctype)
	doc.update(fields)
	doc.name = name or f"{PREFIX}-{frappe.generate_hash(length=8)}"
	doc.db_insert()
	return doc.name


class _Clean(FrappeTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		failures = []
		for doctype in (*CRM_RECORDS, CUSTOMERS):
			try:
				frappe.db.delete(doctype, {"name": ["like", f"{PREFIX}%"]})
				frappe.db.commit()
			except Exception as error:  # noqa: BLE001 - report every scope, strand none silently
				frappe.db.rollback()
				failures.append(f"{doctype}: {error}")
		if failures:
			raise AssertionError(f"test_company_merge left rows behind: {failures}")


class TestCrmRulesOnCustomers(_Clean):
	"""Plan "Unit: CRM side", U-CRM (decision 22)."""

	def test_u_crm_01_sales_user_creating_a_company_is_its_salesperson(self):
		hooks = _customers_hooks("before_insert")
		self.assertTrue(hooks, "no CRM before_insert hook on Customers")
		doc = frappe.new_doc(CUSTOMERS)
		doc.owner = SALES_A
		with patch.dict(frappe.session, {"user": SALES_A}):  # frappe.session is a dict: patch.object cannot reach it
			for hook in hooks:
				with patch.dict(hook.__globals__, {"get_crm_role": lambda user: "CRM Sales User Profile"}):
					hook(doc, "before_insert")
		self.assertEqual(doc.assigned_sales, SALES_A)

	def test_u_crm_02_stack_user_creating_a_customer_leaves_it_unassigned(self):
		hooks = _customers_hooks("before_insert")
		self.assertTrue(hooks, "no CRM before_insert hook on Customers")
		doc = frappe.new_doc(CUSTOMERS)
		doc.owner = "stack-admin@example.com"
		with patch.dict(frappe.session, {"user": "stack-admin@example.com"}):  # frappe.session is a dict: patch.object cannot reach it
			for hook in hooks:
				with patch.dict(hook.__globals__, {"get_crm_role": lambda user: None}):
					hook(doc, "before_insert")
		self.assertFalse(doc.assigned_sales)

	def _company_with_records(self):
		company = _raw(CUSTOMERS, f"{PREFIX}-CUST", sales_reference_name=f"{PREFIX} Nimbus", assigned_sales=SALES_A)
		mine = [_raw(dt, company=company, assigned_sales=SALES_A) for dt in CRM_RECORDS]
		others = [_raw(dt, company=company, assigned_sales=SALES_B) for dt in CRM_RECORDS]
		return company, mine, others

	def test_u_crm_03_salesperson_change_hands_over_only_the_old_salespersons_records(self):
		hooks = _customers_hooks("on_update")
		self.assertTrue(hooks, "no CRM on_update hook on Customers")
		company, mine, others = self._company_with_records()
		doc = frappe.get_doc(CUSTOMERS, company)
		before = frappe.copy_doc(doc)
		doc.assigned_sales = SALES_B
		doc._doc_before_save = before
		for hook in hooks:
			hook(doc, "on_update")
		for doctype, name in zip(CRM_RECORDS, mine):
			self.assertEqual(frappe.db.get_value(doctype, name, "assigned_sales"), SALES_B, doctype)
		third = "company-merge-sales-c@example.com"
		before = frappe.copy_doc(doc)
		doc.assigned_sales = third
		doc._doc_before_save = before
		for hook in hooks:
			hook(doc, "on_update")
		for doctype, name in zip(CRM_RECORDS, others):
			self.assertEqual(frappe.db.get_value(doctype, name, "assigned_sales"), third, doctype)

	def test_u_crm_03_a_record_given_to_a_third_person_stays_with_them(self):
		"""Test 03's records of someone else already belong to the new salesperson, so it cannot tell "move only the
		old salesperson's records" from "move every record". Here the third person's records must not move."""
		hooks = _customers_hooks("on_update")
		self.assertTrue(hooks, "no CRM on_update hook on Customers")
		company = _raw(CUSTOMERS, f"{PREFIX}-CUST", sales_reference_name=f"{PREFIX} Nimbus", assigned_sales=SALES_A)
		third = "company-merge-sales-c@example.com"
		kept = [_raw(dt, company=company, assigned_sales=third) for dt in CRM_RECORDS]
		doc = frappe.get_doc(CUSTOMERS, company)
		doc._doc_before_save = frappe.copy_doc(doc)
		doc.assigned_sales = SALES_B
		for hook in hooks:
			hook(doc, "on_update")
		for doctype, name in zip(CRM_RECORDS, kept):
			self.assertEqual(frappe.db.get_value(doctype, name, "assigned_sales"), third, doctype)

	def test_u_crm_04_unrelated_stack_edit_changes_no_crm_record(self):
		hooks = _customers_hooks("on_update")
		self.assertTrue(hooks, "no CRM on_update hook on Customers")
		company, mine, others = self._company_with_records()
		stamps = {(dt, n): frappe.db.get_value(dt, n, "modified") for dt, n in zip(CRM_RECORDS * 2, mine + others)}
		doc = frappe.get_doc(CUSTOMERS, company)
		doc._doc_before_save = frappe.copy_doc(doc)
		doc.company_gst = "29ZZTMD1234D1Z5"
		for hook in hooks:
			hook(doc, "on_update")
		for (dt, n), stamp in stamps.items():
			self.assertEqual(frappe.db.get_value(dt, n, ["assigned_sales", "modified"]),
			                 (SALES_A if n in mine else SALES_B, stamp))

	def test_u_crm_05_completed_meeting_writes_the_date_without_a_save(self):
		from nirmaan_crm.integrations.controllers.last_meeting_on import on_meeting_update

		company = _raw(CUSTOMERS, f"{PREFIX}-MEET", sales_reference_name=f"{PREFIX} Meet")
		task = frappe._dict(name=f"{PREFIX}-T", type="In Person Meeting", status="Completed", company=company,
		                    contact=None, start_date="2026-12-15")
		task.get_doc_before_save = lambda: frappe._dict(status="Scheduled")
		versions = frappe.db.count("Version", {"ref_doctype": CUSTOMERS, "docname": company})
		with patch("frappe.model.document.Document.save", side_effect=AssertionError("no save of the company")):
			on_meeting_update(task, "on_update")
		self.assertEqual(str(frappe.db.get_value(CUSTOMERS, company, "last_meeting")), "2026-12-15")
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": CUSTOMERS, "docname": company}), versions)

	def test_u_crm_07_rename_list_names_customers_not_crm_company(self):
		self.assertIn((CUSTOMERS, "assigned_sales"), PERSON_EMAIL_FIELDS)
		self.assertNotIn(("CRM Company", "assigned_sales"), PERSON_EMAIL_FIELDS)

	def test_u_crm_07_the_four_other_crm_lists_stay(self):
		for pair in (("CRM BOQ", "assigned_sales"), ("CRM BOQ", "assigned_estimations"),
		             ("CRM Contacts", "assigned_sales"), ("CRM Task", "assigned_sales")):
			self.assertIn(pair, PERSON_EMAIL_FIELDS)

	def test_u_dup_07_the_crm_adds_no_duplicate_check_on_customers(self):
		"""Decision 5: the duplicate check lives in Stack's customers.py. Holds today and after the merge."""
		self.assertEqual(_customers_hooks("validate"), [])


class TestNotSetFilter(_Clean):
	"""U-TYPE-05 (decision 33): the company table offers "Not set" only when some company has no value."""

	def test_u_type_05_not_set_offered_when_a_company_has_no_type(self):
		from nirmaan_crm.api.companies_list import get_company_filter_options

		_raw(CUSTOMERS, f"{PREFIX}-NOTYPE", sales_reference_name=f"{PREFIX} No Type", company_city="Testville")
		options = get_company_filter_options()
		self.assertIn("Not set", [o if isinstance(o, str) else o.get("label") for o in options["company_type"]])


# --- decision 39: nothing reads company_name by mistake, and "CRM Company" is gone ------------------------------

SCAN_DIRS = ("crm/src", "nirmaan_crm")
SCAN_SUFFIXES = {".py", ".ts", ".tsx", ".sql", ".json"}
SKIP_PARTS = {"node_modules", "__pycache__", "patches", "qa"}
# The only files allowed to name company_name (the legal name) after the merge. Extend here, with a reason.
COMPANY_NAME_ALLOWLIST = {
	"crm/src/pages/Companies/Company.tsx",  # U-GUARD-04: the company page's legal-name line
	"crm/src/types/NirmaanCRM/Company.ts",  # the type of that one line (CompanyLegalName)
	"nirmaan_crm/test_company_merge.py",
}
# Release B (step B3) removed the pre-merge company table; only this file names it, to refuse it anywhere else. The
# retire patch lives in patches/, which the scan skips.
OLD_TABLE_ALLOWLIST = {"nirmaan_crm/test_company_merge.py"}


def _scan_files():
	for folder in SCAN_DIRS:
		for path in (APP_ROOT / folder).rglob("*"):
			if path.suffix in SCAN_SUFFIXES and not SKIP_PARTS & set(path.parts) and path.is_file():
				yield path, str(path.relative_to(APP_ROOT))


class TestCompanyNameGuard(FrappeTestCase):
	"""U-GUARD-02, 03, 04. Fails naming each file, so a reviewer sees where."""

	def test_u_guard_02_no_company_name_outside_the_allowlist(self):
		offenders = [rel for path, rel in _scan_files()
		             if rel not in COMPANY_NAME_ALLOWLIST and re.search(r"\bcompany_name\b", path.read_text(errors="ignore"))]
		self.assertEqual(offenders, [])

	def test_u_guard_03_no_crm_company_left(self):
		offenders = [rel for path, rel in _scan_files()
		             if rel not in OLD_TABLE_ALLOWLIST and re.search(r"CRM Company\b(?! Type)|tabCRM Company\b(?! Type)", path.read_text(errors="ignore"))]
		self.assertEqual(offenders, [])

	def test_u_guard_04_allowlisted_files_exist(self):
		"""A stale allowlist entry would hide nothing but mislead; every entry must be a real file."""
		for rel in COMPANY_NAME_ALLOWLIST | OLD_TABLE_ALLOWLIST:
			self.assertTrue((APP_ROOT / rel).exists(), rel)


class TestOldTableRetired(_Clean):
	"""Release B, step B3 (decisions 29 and 36): the pre-merge company table is removed, only once the merge has
	carried every old company over (`patches/v0_0/retire_pre_merge_company_table.py`)."""

	def test_u_b3_the_old_table_is_gone(self):
		self.assertFalse(frappe.db.exists("DocType", "CRM Company"))
		self.assertFalse(frappe.db.table_exists("CRM Company"))

	def test_u_b3_only_carried_or_merged_in_companies_let_the_table_go(self):
		from nirmaan_crm.patches.v0_0.retire_pre_merge_company_table import companies_not_merged
		from nirmaan_stack.services.customer_name_key import name_key

		_raw(CUSTOMERS, legacy_crm_id=f"{PREFIX} Carried", sales_reference_name=f"{PREFIX} Carried Co",
		     name_key=name_key(f"{PREFIX} Carried Co"))
		_raw("CRM Task", company=f"{PREFIX} Linked")
		old = [
			{"name": f"{PREFIX} Carried", "company_name": f"{PREFIX} Carried Co"},  # carried: its old name is kept
			{"name": f"{PREFIX} Dup", "company_name": f"{PREFIX} Carried Co Pvt Ltd"},  # merged in: same key, no links
			{"name": f"{PREFIX} Linked", "company_name": f"{PREFIX} Carried Co"},  # a task still points at it
			{"name": f"{PREFIX} Lost", "company_name": f"{PREFIX} Zebra"},  # no links, but nothing carried its name
		]
		self.assertEqual(companies_not_merged(old), [f"{PREFIX} Linked", f"{PREFIX} Lost"])
