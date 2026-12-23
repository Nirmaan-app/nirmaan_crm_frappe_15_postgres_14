"""
Server-side paginated Project (CRM BOQ) list for the /boqs table and the Home
"Project Review" tab.

Previously the frontend downloaded every BOQ (fields=["*"]), every Project
Estimation and every Contact, then searched, filtered, sorted and computed the
"Project Value" column in the browser. All of that now happens here.
"""

import frappe
from frappe.utils import cint, flt

from nirmaan_crm.api.list_date_filters import build_date_range_filters
from nirmaan_crm.api.list_sorting import sort_rows_like_table
from nirmaan_crm.companies import company_filter_options, company_labels, companies_whose_name_contains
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

PROJECT_FIELDS = [
	"name",
	"boq_name",
	"company",
	"contact",
	"assigned_sales",
	"boq_value",
	"boq_status",
	"boq_sub_status",
	"deal_status",
	"client_deal_status",
	"boq_size",
	"boq_type",
	"boq_submission_date",
	"boq_link",
	"city",
	"remarks",
	"owner",
	"creation",
	"modified",
]
SEARCH_FIELDS = ["boq_name", "company", "boq_status", "owner", "assigned_sales", "contact", "city", "remarks"]
MULTISELECT_FILTER_FIELDS = ["company", "boq_status", "deal_status", "assigned_sales"]
DATETIME_FILTER_FIELDS = ["creation", "modified"]

SORT_FIELDS = {"boq_name", "company", "assigned_sales", "boq_status", "creation", "modified", "deal_status", "boq_value"}
# "boq_value" in the UI shows the computed project value (sum of BOQ-type estimations), sorted as a number.
PROJECT_VALUE_SORT_FIELD = "boq_value"


# --- Filters -----------------------------------------------------------------


def _parse_status_list(value):
	"""JSON list (or list) of statuses -> list of non-empty strings."""
	return normalize_multiselect_values(parse_json(value, [])) or []


def _project_names_with_estimation_status(boq_estimation_statuses, bcs_estimation_statuses):
	"""Projects having a BOQ-type estimation in `boq_estimation_statuses`
	OR a BCS-type estimation in `bcs_estimation_statuses`."""
	project_names = set()
	for document_type, statuses in (("BOQ", boq_estimation_statuses), ("BCS", bcs_estimation_statuses)):
		if not statuses:
			continue
		project_names.update(
			frappe.get_list(
				"CRM Project Estimation",
				filters=[
					["document_type", "=", document_type],
					["status", "in", statuses],
					["parent_project", "is", "set"],
				],
				pluck="parent_project",
				limit=0,
			)
		)
	return project_names


def _build_project_filters(column_filters, status_scope, restrict_to_project_names=None):
	"""Frappe filters for the project list.

	`restrict_to_project_names`: if given, only these projects can match (estimation-status filter).
	"""
	db_filters = []
	if status_scope:
		db_filters.append(["boq_status", "in", status_scope])
	for field in MULTISELECT_FILTER_FIELDS:
		values = normalize_multiselect_values(column_filters.get(field))
		if values:
			db_filters.append([field, "in", values])
	for field in DATETIME_FILTER_FIELDS:
		db_filters += build_date_range_filters(field, column_filters.get(field), is_datetime=True)
	if restrict_to_project_names is not None:
		db_filters.append(["name", "in", list(restrict_to_project_names)])
	return db_filters


# --- Project value and contact name ------------------------------------------


def _boq_estimation_total_by_project(project_names=None):
	"""{project: sum of BOQ-type estimation values}. Only projects with BOQ-type estimations appear.

	Pass `project_names` to limit the query; None means every project.
	"""
	filters = [["document_type", "=", "BOQ"], ["parent_project", "is", "set"]]
	if project_names is not None:
		if not project_names:
			return {}
		filters.append(["parent_project", "in", project_names])
	rows = frappe.get_list(
		"CRM Project Estimation",
		fields=["parent_project", "sum(value) as estimation_total"],
		filters=filters,
		group_by="parent_project",
		order_by="parent_project asc",
		limit=0,
	)
	return {row.parent_project: flt(row.estimation_total) for row in rows}


def _compute_project_value(project_name, boq_value, estimation_total_by_project):
	"""Same rule as the old frontend: BOQ estimation total if the project has any, else boq_value."""
	if project_name in estimation_total_by_project:
		return estimation_total_by_project[project_name]
	if boq_value in (None, ""):
		return None
	try:
		return float(boq_value)
	except (TypeError, ValueError):
		return None


def _contact_full_name_by_id(contact_ids):
	contact_ids = [contact_id for contact_id in set(contact_ids) if contact_id]
	if not contact_ids:
		return {}
	rows = frappe.get_list(
		"CRM Contacts",
		fields=["name", "first_name", "last_name"],
		filters=[["name", "in", contact_ids]],
		limit=0,
	)
	return {row.name: f"{row.first_name or ''} {row.last_name or ''}".strip() for row in rows}


def _attach_project_value_and_contact_name(projects, estimation_total_by_project=None):
	"""Add `project_value`, `contact_name` and `company_label` (the company's shown name; the row's `company` is its
	CUST ID since the company merge) to each project row."""
	if not projects:
		return projects
	if estimation_total_by_project is None:
		estimation_total_by_project = _boq_estimation_total_by_project([project.name for project in projects])
	contact_full_name_by_id = _contact_full_name_by_id(project.contact for project in projects)
	company_label_by_id = company_labels(project.company for project in projects)
	for project in projects:
		project["company_label"] = company_label_by_id.get(project.company) or project.company
		project["project_value"] = _compute_project_value(
			project.name, project.boq_value, estimation_total_by_project
		)
		project["contact_name"] = contact_full_name_by_id.get(project.contact) or None
	return projects


# --- Ordering -------------------------------------------------------------------


def _project_names_sorted_like_table(db_filters, search_filters, sort_field, sort_order, estimation_total_by_project):
	"""Names of every matching project, sorted exactly as the frontend table sorted them.

	Only the columns needed for ordering are fetched. Rows start in the table's default
	order (last modified first), which the sort keeps for ties.
	"""
	sorting_by_project_value = sort_field == PROJECT_VALUE_SORT_FIELD
	fields = ["name", "modified"] + (["boq_value"] if sorting_by_project_value else [sort_field])
	sorting_by_company = sort_field == "company"  # by the company's shown name, not its CUST ID
	projects = frappe.get_list(
		"CRM BOQ",
		fields=list(dict.fromkeys(fields)),
		filters=db_filters,
		or_filters=search_filters,
		order_by="modified desc, name asc",
		limit=0,
	)
	if sorting_by_project_value:
		for project in projects:
			project["project_value"] = _compute_project_value(
				project.name, project.boq_value, estimation_total_by_project
			)
		projects = sort_rows_like_table(projects, "project_value", sort_order, numeric=True)
	elif sorting_by_company:
		company_label_by_id = company_labels(project.company for project in projects)
		for project in projects:
			project["company_label"] = company_label_by_id.get(project.company) or project.company or ""
		projects = sort_rows_like_table(projects, "company_label", sort_order)
	else:
		projects = sort_rows_like_table(projects, sort_field, sort_order)
	return [project.name for project in projects]


def _fetch_projects_in_order(project_names):
	"""Full project rows for `project_names`, in the same order."""
	if not project_names:
		return []
	project_by_name = {
		project.name: project
		for project in frappe.get_list(
			"CRM BOQ", fields=PROJECT_FIELDS, filters=[["name", "in", project_names]], limit=0
		)
	}
	return [project_by_name[name] for name in project_names if name in project_by_name]


# --- Endpoints -------------------------------------------------------------------


@frappe.whitelist()
def get_projects_list(
	page=1,
	page_size=50,
	search=None,
	filters=None,
	sort_by=None,
	sort_order=None,
	status_scope=None,
	boq_estimation_statuses=None,
	bcs_estimation_statuses=None,
	export=0,
):
	"""
	Paginated, filtered, sorted project (CRM BOQ) list.

	Args:
	    page: 1-based page number.
	    page_size: rows per page (max 500).
	    search: free text matched against name, company, status, owner, sales, contact, city, remarks.
	    filters: JSON object {column_id: value}. Multi-select columns (company, boq_status,
	        deal_status, assigned_sales) take a list; date columns (creation, modified) take
	        {operator, value}.
	    sort_by: column id. "boq_value" sorts by the computed project value. Defaults to modified.
	    sort_order: "asc" or "desc".
	    status_scope: JSON list restricting boq_status (used by Home -> Project Review).
	    boq_estimation_statuses / bcs_estimation_statuses: JSON lists of CRM Project Estimation
	        statuses. Keep projects having a BOQ-type estimation in the first list OR a
	        BCS-type estimation in the second.
	    export: 1 to return every matching row (ignores pagination), for CSV export.

	Returns:
	    {"data": [...], "total_count": int, "page": int, "page_size": int}
	    Each row also carries `project_value`, `contact_name` and `company_label`.
	"""
	column_filters = parse_json(filters, {})
	export = cint(export)
	limit_start, page_size, page = parse_pagination(page, page_size)
	sort_field, sort_order = parse_sort(sort_by, sort_order, SORT_FIELDS, "modified", "desc")
	boq_estimation_statuses = _parse_status_list(boq_estimation_statuses)
	bcs_estimation_statuses = _parse_status_list(bcs_estimation_statuses)

	estimation_matched_project_names = None
	if boq_estimation_statuses or bcs_estimation_statuses:
		estimation_matched_project_names = _project_names_with_estimation_status(
			boq_estimation_statuses, bcs_estimation_statuses
		)
		if not estimation_matched_project_names:
			return paginated_response([], 0, page, page_size)

	db_filters = _build_project_filters(
		column_filters, _parse_status_list(status_scope), estimation_matched_project_names
	)
	search_filters = build_search_or_filters(search, SEARCH_FIELDS)
	# A deal stores its company's CUST ID: a search also finds deals of companies whose name matches (decision 31).
	matching_company_ids = companies_whose_name_contains(search)
	if matching_company_ids:
		search_filters.append(["company", "in", matching_company_ids])

	# Project value needs every project's estimation total when sorting by it;
	# otherwise totals are fetched only for the page's projects.
	estimation_total_by_project = (
		_boq_estimation_total_by_project() if sort_field == PROJECT_VALUE_SORT_FIELD else None
	)
	sorted_project_names = _project_names_sorted_like_table(
		db_filters, search_filters, sort_field, sort_order, estimation_total_by_project
	)
	projects = _fetch_projects_in_order(slice_page(sorted_project_names, limit_start, page_size, export))
	return paginated_response(
		_attach_project_value_and_contact_name(projects, estimation_total_by_project),
		len(sorted_project_names),
		page,
		page_size,
	)


@frappe.whitelist()
def get_project_filter_options(status_scope=None):
	"""Distinct values for the multi-select column filters of the project table. The company filter's choices are
	{value: CUST ID, label: the company's shown name} (decision 31); the others are plain values."""
	scope = _parse_status_list(status_scope)
	scope_filters = [["boq_status", "in", scope]] if scope else []
	options = {field: get_distinct_values("CRM BOQ", field, scope_filters) for field in MULTISELECT_FILTER_FIELDS}
	options["company"] = company_filter_options(options["company"])
	return options
