"""The CRM's companies on Stack's Customers (`nirmaan_crm/companies.py`) and the lists that name them: deals
(`api/projects_list.py`), tasks (`api/get_sales_tasks.py`) and the reports (`api/users/`, `api/reports/`), company
merge decisions 31 and 39. A deal or task stores its company's CUST ID, and the lists and reports show, search, filter
and sort by the company's name.

Runs on Stack's site (both apps). Fixtures are raw inserts (no hooks) of invented rows prefixed TESTCRMCO, purged
after a rollback.

    bench --site <stack site> run-tests --module nirmaan_crm.test_companies
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from nirmaan_crm.api.companies_list import NOT_SET_FILTER_VALUE, get_companies_list, get_company_filter_options
from nirmaan_crm.api.get_sales_tasks import get_sales_tasks
from nirmaan_crm.api.global_search import global_search
from nirmaan_crm.api.old_company_links import find_company_for_old_link
from nirmaan_crm.api.projects_list import get_project_filter_options, get_projects_list
from nirmaan_crm.api.reports.sales_cohort import get_sales_cohort_report
from nirmaan_crm.api.users.get__exception_data import get_company_exception_report
from nirmaan_crm.api.users.get_sales_performance import get_sales_performance_metrics
from nirmaan_crm.companies import (
	COMPANY_DOCTYPE,
	companies_whose_name_contains,
	company_filter_options,
	company_labels,
)
from nirmaan_crm.people import ROLE_FIELD, list_crm_people

PREFIX = "TESTCRMCO"


def _raw(doctype, **fields):
	doc = frappe.new_doc(doctype)
	doc.update(fields)
	doc.name = f"{PREFIX}-{frappe.generate_hash(length=8)}"
	doc.db_insert()
	return doc.name


class TestCompanies(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		word = f"Zqarka{frappe.generate_hash(length=4)}"  # a made-up word no real company holds
		cls.word = word
		# A real salesperson of the site owns the first company and its deal, so the per-salesperson reports list them.
		sales_people = list_crm_people(filters={ROLE_FIELD: "CRM Sales User Profile"}, fields=["email"], limit=1)
		cls.salesperson = sales_people[0].email if sales_people else None
		cls.arka = _raw(COMPANY_DOCTYPE, sales_reference_name=f"{word} Turnkey", assigned_sales=cls.salesperson,
		                priority="High")
		cls.nimbus = _raw(COMPANY_DOCTYPE, sales_reference_name=f"Aaa {word} Nimbus")
		cls.deals = [
			_raw("CRM BOQ", boq_name=f"{PREFIX} arka deal", company=cls.arka, boq_status="New",
			     assigned_sales=cls.salesperson, creation=frappe.utils.now_datetime()),
			_raw("CRM BOQ", boq_name=f"{PREFIX} nimbus deal", company=cls.nimbus, boq_status="New"),
		]
		cls.task = _raw("CRM Task", title=f"{PREFIX} task", company=cls.arka, task_profile="Sales", status="Scheduled",
		                start_date="2026-12-22")
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		failures = []
		for doctype, names in (("CRM Task", [cls.task]), ("CRM BOQ", cls.deals), (COMPANY_DOCTYPE, [cls.arka, cls.nimbus])):
			try:
				frappe.db.delete(doctype, {"name": ["in", names]})
				frappe.db.commit()
			except Exception as error:  # noqa: BLE001 - report every scope, strand none silently
				frappe.db.rollback()
				failures.append(f"{doctype}: {error}")
		super().tearDownClass()
		if failures:
			raise AssertionError(f"test_companies left rows behind: {failures}")

	# --- the shared helpers ------------------------------------------------------------------------------------

	def test_labels_are_the_sales_reference_names(self):
		self.assertEqual(company_labels([self.arka, self.nimbus, None]),
		                 {self.arka: f"{self.word} Turnkey", self.nimbus: f"Aaa {self.word} Nimbus"})

	def test_search_by_name_finds_the_company_ids(self):
		self.assertEqual(set(companies_whose_name_contains(self.word.lower())), {self.arka, self.nimbus})
		self.assertEqual(companies_whose_name_contains("  "), [])

	def test_filter_options_carry_the_id_and_the_name_sorted_by_name(self):
		self.assertEqual(company_filter_options([self.arka, self.nimbus, "TESTCRMCO-not-a-company"]), [
			{"value": self.nimbus, "label": f"Aaa {self.word} Nimbus"},
			{"value": "TESTCRMCO-not-a-company", "label": "TESTCRMCO-not-a-company"},
			{"value": self.arka, "label": f"{self.word} Turnkey"},
		])

	# --- the deals list ----------------------------------------------------------------------------------------

	def _deals(self, **kwargs):
		rows = get_projects_list(filters=frappe.as_json({"company": [self.arka, self.nimbus]}), page_size=50,
		                         **kwargs)["data"]
		return [(row["name"], row["company_label"]) for row in rows]

	def test_each_deal_row_names_its_company(self):
		self.assertEqual(dict(self._deals()), {self.deals[0]: f"{self.word} Turnkey",
		                                       self.deals[1]: f"Aaa {self.word} Nimbus"})

	def test_a_search_finds_deals_by_their_companys_name(self):
		self.assertEqual([name for name, _ in self._deals(search="Turnkey")], [self.deals[0]])

	def test_sorting_by_company_sorts_by_its_name(self):
		self.assertEqual([name for name, _ in self._deals(sort_by="company", sort_order="asc")],
		                 [self.deals[1], self.deals[0]])

	def test_the_company_filter_offers_names(self):
		options = {option["value"]: option["label"] for option in get_project_filter_options()["company"]}
		self.assertEqual(options[self.arka], f"{self.word} Turnkey")

	# --- the task list -----------------------------------------------------------------------------------------

	def test_each_task_names_its_company_and_the_filter_offers_names(self):
		result = get_sales_tasks("Sales")
		[task] = [row for row in result["tasks"] if row["name"] == self.task]
		self.assertEqual(task["company_label"], f"{self.word} Turnkey")
		options = {option["value"]: option["label"] for option in result["filter_options"]["companies"]}
		self.assertEqual(options[self.arka], f"{self.word} Turnkey")

	# --- the reports ---------------------------------------------------------------------------------------------

	def _needs_a_salesperson(self):
		if not self.salesperson:
			self.skipTest("this site has no CRM Sales user to own the fixtures")

	def test_the_exception_report_names_each_company(self):
		self._needs_a_salesperson()
		[group] = [group for group in get_company_exception_report() if any(
			row["company_label"] == f"{self.word} Turnkey" for row in group["companies"])]
		self.assertTrue(group["companies"])

	def test_the_sales_performance_report_names_each_assigned_company(self):
		self._needs_a_salesperson()
		[metrics] = [metrics for metrics in get_sales_performance_metrics() if metrics["email"] == self.salesperson]
		names = {company["name"]: company.get("sales_reference_name") for company in metrics["TAC_this_week"]}
		self.assertEqual(names[self.arka], f"{self.word} Turnkey")

	def test_the_cohort_report_names_each_deals_company(self):
		self._needs_a_salesperson()
		this_month = frappe.utils.now_datetime().strftime("%Y-%m")
		report = get_sales_cohort_report([this_month], [self.salesperson])
		[deal] = [row for row in report["projects"] if row["name"] == self.deals[0]]
		self.assertEqual(deal["company_label"], f"{self.word} Turnkey")

	# --- "Not set" and Unassigned (decisions 27 and 33) ---------------------------------------------------------

	def _listed(self, **column_filters):
		rows = get_companies_list(search=self.word, filters=frappe.as_json(column_filters), page_size=50)["data"]
		return {row["name"] for row in rows}

	def test_not_set_finds_the_companies_with_no_type_and_keeps_other_choices(self):
		# the fixtures have no type; giving one a type shows the filter keeps "empty OR chosen"
		type_name = frappe.db.get_value("CRM Company Type", {}, "name")
		frappe.db.set_value(COMPANY_DOCTYPE, self.nimbus, "company_type", type_name, update_modified=False)
		try:
			self.assertEqual(self._listed(company_type=[NOT_SET_FILTER_VALUE]), {self.arka})
			self.assertEqual(self._listed(company_type=[NOT_SET_FILTER_VALUE, type_name]), {self.arka, self.nimbus})
			self.assertEqual(self._listed(company_type=[type_name]), {self.nimbus})
		finally:
			frappe.db.rollback()

	def test_unassigned_finds_the_companies_with_no_salesperson(self):
		self.assertEqual(self._listed(assigned_sales=[NOT_SET_FILTER_VALUE]), {self.nimbus})

	def test_the_filters_offer_not_set_and_unassigned(self):
		options = get_company_filter_options()
		self.assertIn({"value": NOT_SET_FILTER_VALUE, "label": "Unassigned"}, options["assigned_sales"])
		self.assertIn({"value": NOT_SET_FILTER_VALUE, "label": "Not set"}, options["company_city"])

	def test_a_sales_user_finds_their_own_and_unassigned_companies_not_anothers(self):
		self._needs_a_salesperson()
		other = _raw(COMPANY_DOCTYPE, sales_reference_name=f"{self.word} Elsewhere", assigned_sales="someone-else@example.com")
		try:
			frappe.set_user(self.salesperson)
			found = {row["name"] for row in global_search(self.word, "CRM Sales User Profile") if row["doctype"] == COMPANY_DOCTYPE}
		finally:
			frappe.set_user("Administrator")
			frappe.db.delete(COMPANY_DOCTYPE, {"name": other})
			frappe.db.commit()
		self.assertEqual(found, {self.arka, self.nimbus})


class TestOldCompanyLinks(FrappeTestCase):
	"""Decision 16: a link from before the merge (`?id=<old name>`) finds its company by the old ID the merge stored,
	else by the name key: one match, several, or none."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		from nirmaan_stack.services.customer_name_key import name_key

		word = f"Zqold{frappe.generate_hash(length=4)}"
		cls.word = word
		cls.moved = _raw(COMPANY_DOCTYPE, sales_reference_name=f"{word} Moved", legacy_crm_id=f"{word} Old Name",
		                 name_key=name_key(f"{word} Moved"))
		cls.single = _raw(COMPANY_DOCTYPE, sales_reference_name=f"{word} Single Design",
		                  name_key=name_key(f"{word} Single Design"))
		cls.twins = [_raw(COMPANY_DOCTYPE, sales_reference_name=f"{word} Twin", company_city=city,
		                  name_key=name_key(f"{word} Twin")) for city in ("Pune", "Delhi")]
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		frappe.db.delete(COMPANY_DOCTYPE, {"name": ["in", [cls.moved, cls.single, *cls.twins]]})
		frappe.db.commit()
		super().tearDownClass()

	def _found(self, old_id):
		return [row["name"] for row in find_company_for_old_link(old_id)]

	def test_the_old_id_the_merge_stored_finds_the_company(self):
		self.assertEqual(self._found(f"{self.word} Old Name"), [self.moved])

	def test_the_name_key_finds_a_merged_duplicates_survivor(self):
		self.assertEqual(self._found(f"{self.word.lower()} single design pvt ltd"), [self.single])

	def test_several_name_key_matches_are_all_returned(self):
		self.assertEqual(set(self._found(f"{self.word} Twin Private Limited")), set(self.twins))

	def test_no_match_and_a_name_of_only_endings_find_nothing(self):
		self.assertEqual(self._found(f"{self.word} Nobody"), [])
		self.assertEqual(self._found("Pvt Ltd"), [])
