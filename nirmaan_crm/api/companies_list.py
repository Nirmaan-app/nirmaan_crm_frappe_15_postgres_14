"""
Server-side paginated Company list for the /companies table.

Replaces get_modified_crm_company.get_modified_crm_companies, which returned
every company and ran ~5 queries per company. Here:
  * search / column filters / sort / pagination run on the server;
  * meeting, remarks and BOQ details are fetched only for the companies on the
    requested page, using a fixed number of batched queries.
"""

from collections import defaultdict

import frappe
from frappe.utils import add_days, cint, getdate, nowdate

from nirmaan_crm.api.list_date_filters import build_date_range_filters, matches_date_filter
from nirmaan_crm.companies import COMPANY_DOCTYPE, COMPANY_NAME_FIELD, NICKNAME_FIELD
from nirmaan_crm.api.list_sorting import sort_rows_like_table
from nirmaan_crm.api.list_utils import (
	build_search_or_filters,
	get_distinct_values,
	normalize_multiselect_values,
	paginated_response,
	parse_json,
	parse_pagination,
	parse_sort,
	slice_page,
)

# Since the company merge a company is a Customers row: the CRM shows its sales reference name and nickname
# (`nirmaan_crm/companies.py`), never its legal name.
COMPANY_FIELDS = [
	"name",
	COMPANY_NAME_FIELD,
	NICKNAME_FIELD,
	"company_city",
	"assigned_sales",
	"priority",
	"last_meeting",
	"company_type",
]
SEARCH_FIELDS = [COMPANY_NAME_FIELD, NICKNAME_FIELD, "company_city", "assigned_sales", "priority", "company_type"]
MULTISELECT_FILTER_FIELDS = ["company_type", "company_city", "assigned_sales", "priority"]

# "Not set" in a column filter (company merge decisions 27 and 33): companies from Stack start with no type or city,
# and a company can have no salesperson. The marker is the one Stack's tables use (NOT_SET_FACET_VALUE), so it cannot
# collide with a real value; each column has its own label for it.
NOT_SET_FILTER_VALUE = "__NOT_SET__"
NOT_SET_LABELS = {
	"company_type": "Not set",
	"company_city": "Not set",
	"assigned_sales": "Unassigned",
	"priority": "Not set",
}

SORT_FIELDS = {
	COMPANY_NAME_FIELD,
	"company_type",
	"company_city",
	"assigned_sales",
	"priority",
	"last_meeting",
	"next_meeting_date",  # computed from CRM Task
	"boqs",  # computed from CRM BOQ (badge count)
}
NUMERIC_SORT_FIELDS = {"boqs"}

BOQ_DETAIL_FIELDS = [
	"name",
	"boq_name",
	"boq_status",
	"boq_sub_status",
	"boq_value",
	"boq_submission_date",
	"remarks",
	"creation",
]
CLOSED_BOQ_STATUSES = ["Won", "Lost", "Dropped"]
MAX_BOQS_PER_BADGE = 5  # The Active and Hot BOQ badges list at most this many BOQs


# --- Filters -----------------------------------------------------------------


def _build_company_filters(column_filters):
	"""Frappe filters for the company columns stored in the database. A column whose choice includes "Not set" is
	left to `_not_set_choices`: "empty OR one of these values" does not fit one database filter."""
	db_filters = []
	for field in MULTISELECT_FILTER_FIELDS:
		values = normalize_multiselect_values(column_filters.get(field))
		if values and NOT_SET_FILTER_VALUE not in values:
			db_filters.append([field, "in", values])
	db_filters += build_date_range_filters("last_meeting", column_filters.get("last_meeting"))
	return db_filters


def _not_set_choices(column_filters):
	"""{field: the other values chosen} for each column whose filter includes "Not set"."""
	choices = {}
	for field in MULTISELECT_FILTER_FIELDS:
		values = normalize_multiselect_values(column_filters.get(field)) or []
		if NOT_SET_FILTER_VALUE in values:
			choices[field] = {value for value in values if value != NOT_SET_FILTER_VALUE}
	return choices


def _matches_not_set_choices(company, not_set_choices):
	"""True when, in every such column, the company's value is empty or one of the other values chosen."""
	return all(not company.get(field) or company.get(field) in others for field, others in not_set_choices.items())


def _upcoming_meeting_filters(today):
	"""In-person meetings from today onwards that are not completed or incomplete."""
	return [
		["type", "=", "In Person Meeting"],
		["status", "not in", ["Completed", "Incomplete"]],
		["start_date", ">=", today],
	]


# --- Computed columns for sorting / filtering (all companies, grouped queries) --


def _next_meeting_date_by_company(today):
	"""{company: earliest upcoming in-person meeting date} for every company, in one grouped query."""
	rows = frappe.get_list(
		"CRM Task",
		fields=["company", "min(start_date) as next_meeting_date"],
		filters=_upcoming_meeting_filters(today) + [["company", "is", "set"]],
		group_by="company",
		order_by="company asc",
		limit=0,
	)
	return {row.company: row.next_meeting_date for row in rows}


def _boq_badge_count_by_company(today):
	"""{company: number of BOQs shown in the BOQs column} (active + hot + created in last 30 days)."""
	thirty_days_ago = add_days(today, -30)
	count_by_company = defaultdict(int)
	badge_queries = [
		# (filters, cap)
		([["boq_status", "not in", CLOSED_BOQ_STATUSES]], MAX_BOQS_PER_BADGE),  # Active
		([["deal_status", "=", "Hot"]], MAX_BOQS_PER_BADGE),  # Hot
		([["creation", ">=", str(thirty_days_ago)]], None),  # Recent (not capped)
	]
	for badge_filters, cap in badge_queries:
		rows = frappe.get_list(
			"CRM BOQ",
			fields=["company", "count(name) as boq_count"],
			filters=badge_filters + [["company", "is", "set"]],
			group_by="company",
			order_by="company asc",
			limit=0,
		)
		for row in rows:
			count_by_company[row.company] += min(row.boq_count, cap) if cap else row.boq_count
	return count_by_company


# --- Row details for the page being returned (batched per page) ---------------


def _first_row_per_company(rows):
	"""{company: first row for that company}. `rows` must already be ordered."""
	first_row_by_company = {}
	for row in rows:
		first_row_by_company.setdefault(row.company, row)
	return first_row_by_company


def _next_meeting_by_company(company_names, today):
	"""{company: earliest upcoming in-person meeting task (name, start_date)}."""
	return _first_row_per_company(
		frappe.get_list(
			"CRM Task",
			fields=["company", "name", "start_date"],
			filters=_upcoming_meeting_filters(today) + [["company", "in", company_names]],
			order_by="start_date asc",
			limit=0,
		)
	)


def _last_meeting_in_7_days_by_company(company_names, today):
	"""{company: latest completed in-person meeting task in the last 7 days}."""
	return _first_row_per_company(
		frappe.get_list(
			"CRM Task",
			fields=["company", "start_date"],
			filters=[
				["type", "=", "In Person Meeting"],
				["status", "=", "Completed"],
				["start_date", ">=", add_days(today, -7)],
				["start_date", "<=", today],
				["company", "in", company_names],
			],
			order_by="start_date desc",
			limit=0,
		)
	)


def _next_meeting_in_14_days_by_company(company_names, today):
	"""{company: earliest pending/scheduled in-person meeting task in the next 14 days}."""
	return _first_row_per_company(
		frappe.get_list(
			"CRM Task",
			fields=["company", "start_date"],
			filters=[
				["type", "=", "In Person Meeting"],
				["status", "in", ["Pending", "Scheduled"]],
				["start_date", ">=", today],
				["start_date", "<=", add_days(today, 14)],
				["company", "in", company_names],
			],
			order_by="start_date asc",
			limit=0,
		)
	)


def _last_three_completed_tasks_by_company(company_names):
	"""{company: up to 3 most recently modified completed tasks (company, remarks, modified)}."""
	tasks_by_company = defaultdict(list)
	for task in frappe.get_list(
		"CRM Task",
		fields=["company", "remarks", "modified"],
		filters=[["status", "=", "Completed"], ["company", "in", company_names]],
		order_by="modified desc",
		limit=0,
	):
		if len(tasks_by_company[task.company]) < 3:
			tasks_by_company[task.company].append(task)
	return tasks_by_company


def _boq_lists_by_company(company_names, today):
	"""Returns (active_boqs_by_company, hot_boqs_by_company, last_30_days_boqs_by_company)."""
	thirty_days_ago = getdate(add_days(today, -30))
	active_boqs_by_company = defaultdict(list)
	hot_boqs_by_company = defaultdict(list)
	last_30_days_boqs_by_company = defaultdict(list)
	for boq in frappe.get_list(
		"CRM BOQ",
		fields=BOQ_DETAIL_FIELDS + ["company", "deal_status"],
		filters=[["company", "in", company_names]],
		order_by="modified desc",
		limit=0,
	):
		company = boq.pop("company")
		deal_status = boq.pop("deal_status")
		if (boq.boq_status or "") not in CLOSED_BOQ_STATUSES and len(active_boqs_by_company[company]) < MAX_BOQS_PER_BADGE:
			active_boqs_by_company[company].append(boq)
		if deal_status == "Hot" and len(hot_boqs_by_company[company]) < MAX_BOQS_PER_BADGE:
			hot_boqs_by_company[company].append(boq)
		if boq.creation and getdate(boq.creation) >= thirty_days_ago:
			last_30_days_boqs_by_company[company].append(boq)
	return active_boqs_by_company, hot_boqs_by_company, last_30_days_boqs_by_company


def _start_date_as_string(task):
	return task.start_date.strftime("%Y-%m-%d") if task else None


def _attach_company_details(companies, today):
	"""Add meeting, remarks and BOQ details to `companies` (one page)."""
	if not companies:
		return companies

	company_names = [company["name"] for company in companies]
	next_meeting_by_company = _next_meeting_by_company(company_names, today)
	last_meeting_in_7_days_by_company = _last_meeting_in_7_days_by_company(company_names, today)
	next_meeting_in_14_days_by_company = _next_meeting_in_14_days_by_company(company_names, today)
	last_three_completed_tasks_by_company = _last_three_completed_tasks_by_company(company_names)
	active_boqs_by_company, hot_boqs_by_company, last_30_days_boqs_by_company = _boq_lists_by_company(
		company_names, today
	)

	for company in companies:
		name = company["name"]
		next_meeting = next_meeting_by_company.get(name)
		company["next_meeting_date"] = next_meeting.start_date if next_meeting else None
		company["next_meeting_id"] = next_meeting.name if next_meeting else None
		company["last_meeting_in_7_days"] = _start_date_as_string(last_meeting_in_7_days_by_company.get(name))
		company["next_meeting_in_14_days"] = _start_date_as_string(next_meeting_in_14_days_by_company.get(name))
		company["last_three_remarks_from_tasks"] = [
			{"remarks": task.remarks, "modified": task.modified.strftime("%Y-%m-%d") if task.modified else None}
			for task in last_three_completed_tasks_by_company.get(name, [])
			if task.remarks
		]
		company["active_boq"] = active_boqs_by_company.get(name, [])
		company["hot_boq"] = hot_boqs_by_company.get(name, [])
		company["last_30_days_boqs"] = last_30_days_boqs_by_company.get(name, [])
	return companies


# --- Ordering -------------------------------------------------------------------


def _in_default_order(companies):
	"""The order the old endpoint returned: next meeting (desc), then last meeting (desc),
	empty values last, then name. The table's sort keeps this order for ties."""
	companies = sorted(companies, key=lambda company: company.name)
	return sorted(
		companies,
		key=lambda company: (
			(company.next_meeting_date is not None, company.next_meeting_date or ""),
			(company.last_meeting is not None, company.last_meeting or ""),
		),
		reverse=True,
	)


def _fetch_matching_companies_sorted(
	db_filters, search_filters, sort_field, sort_order, next_meeting_date_filter, today, not_set_choices=None
):
	"""Every matching company, sorted exactly as the frontend table sorted it."""
	companies = frappe.get_list(
		COMPANY_DOCTYPE,
		fields=COMPANY_FIELDS,
		filters=db_filters,
		or_filters=search_filters,
		limit=0,
	)
	if not_set_choices:
		companies = [company for company in companies if _matches_not_set_choices(company, not_set_choices)]
	next_meeting_date_by_company = _next_meeting_date_by_company(today)
	for company in companies:
		company["next_meeting_date"] = next_meeting_date_by_company.get(company.name)
	if next_meeting_date_filter:
		companies = [
			company for company in companies if matches_date_filter(company.next_meeting_date, next_meeting_date_filter)
		]
	if sort_field == "boqs":
		boq_count_by_company = _boq_badge_count_by_company(today)
		for company in companies:
			company["boqs"] = boq_count_by_company.get(company.name, 0)

	return sort_rows_like_table(
		_in_default_order(companies), sort_field, sort_order, numeric=sort_field in NUMERIC_SORT_FIELDS
	)


# --- Endpoints -------------------------------------------------------------------


@frappe.whitelist()
def get_companies_list(page=1, page_size=50, search=None, filters=None, sort_by=None, sort_order=None, export=0):
	"""
	Paginated, filtered, sorted company list.

	Args:
	    page: 1-based page number.
	    page_size: rows per page (max 500).
	    search: free text matched against name, nickname, city, sales, priority and type.
	    filters: JSON object {column_id: value}. Multi-select columns take a list of values;
	        date columns (last_meeting, next_meeting_date) take {operator, value}.
	    sort_by: column id. Defaults to next_meeting_date.
	    sort_order: "asc" or "desc".
	    export: 1 to return every matching row (ignores pagination), for CSV export.

	Returns:
	    {"data": [...], "total_count": int, "page": int, "page_size": int}
	"""
	column_filters = parse_json(filters, {})
	export = cint(export)
	limit_start, page_size, page = parse_pagination(page, page_size)
	sort_field, sort_order = parse_sort(sort_by, sort_order, SORT_FIELDS, "next_meeting_date", "desc")
	today = nowdate()

	matching_companies = _fetch_matching_companies_sorted(
		_build_company_filters(column_filters),
		build_search_or_filters(search, SEARCH_FIELDS),
		sort_field,
		sort_order,
		column_filters.get("next_meeting_date"),
		today,
		_not_set_choices(column_filters),
	)
	companies = slice_page(matching_companies, limit_start, page_size, export)
	return paginated_response(_attach_company_details(companies, today), len(matching_companies), page, page_size)


@frappe.whitelist()
def get_company_filter_options():
	"""The choices of each multi-select column filter of the company table: {field: [{"value", "label"}]}, its
	distinct values, then "Not set" ("Unassigned" for the salesperson) when some company has none."""
	return {field: _filter_options(field) for field in MULTISELECT_FILTER_FIELDS}


def _filter_options(field):
	options = [{"value": value, "label": value} for value in get_distinct_values(COMPANY_DOCTYPE, field)]
	if frappe.get_list(COMPANY_DOCTYPE, filters=[[field, "is", "not set"]], pluck="name", limit=1):
		options.append({"value": NOT_SET_FILTER_VALUE, "label": NOT_SET_LABELS[field]})
	return options
