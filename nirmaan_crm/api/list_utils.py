"""
Shared helpers for server-side paginated list endpoints.

The frontend DataTable sends its state (search text, column filters, sort,
page) to the backend instead of downloading every record and filtering in the
browser. These helpers read that request, build the matching Frappe filters
and return pages in a common response shape.

Date column filters live in list_date_filters.py; sorting lives in list_sorting.py.
"""

import json

import frappe

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 500


# --- Reading the request -----------------------------------------------------


def parse_json(value, default):
	"""Accept either an already-decoded value or a JSON string."""
	if value in (None, ""):
		return default
	if isinstance(value, str):
		try:
			return json.loads(value)
		except ValueError:
			frappe.throw(f"Invalid JSON parameter: {value[:100]}")
	return value


def parse_pagination(page, page_size):
	"""Return (limit_start, page_size, page) with sane bounds. page is 1-based."""
	try:
		page = max(int(page or 1), 1)
	except (TypeError, ValueError):
		page = 1
	try:
		page_size = int(page_size or DEFAULT_PAGE_SIZE)
	except (TypeError, ValueError):
		page_size = DEFAULT_PAGE_SIZE
	page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
	return (page - 1) * page_size, page_size, page


def parse_sort(sort_by, sort_order, allowed_fields, default_field, default_order="desc"):
	"""Validate the requested sort against an allow-list (prevents SQL injection)."""
	field = sort_by if sort_by in allowed_fields else default_field
	order = (sort_order or default_order).lower()
	if order not in ("asc", "desc"):
		order = default_order
	return field, order


# --- Building filters --------------------------------------------------------


def normalize_multiselect_values(filter_value):
	"""Normalise a multi-select column filter to a non-empty list of strings, or None if empty."""
	if filter_value in (None, "", []):
		return None
	if not isinstance(filter_value, list):
		filter_value = [filter_value]
	values = [str(v) for v in filter_value if v not in (None, "")]
	return values or None


def build_search_or_filters(search, fields):
	"""OR filters matching `search` anywhere in any of `fields` (case-insensitive on Postgres)."""
	search = (search or "").strip()
	if not search:
		return []
	# Escape LIKE wildcards so a user typing % or _ searches for them literally.
	escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
	return [[field, "like", f"%{escaped}%"] for field in fields]


# --- Fetching and paging -----------------------------------------------------


def slice_page(rows, limit_start, page_size, export=False):
	"""One page of an already sorted in-memory list (all rows when export=True)."""
	return rows if export else rows[limit_start : limit_start + page_size]


def paginated_response(rows, total_count, page, page_size):
	"""Response shape shared by every paginated list endpoint."""
	return {"data": rows, "total_count": total_count, "page": page, "page_size": page_size}


def get_distinct_values(doctype, fieldname, filters=None):
	"""Sorted distinct non-empty values of a column, respecting user permissions."""
	rows = frappe.get_list(
		doctype,
		fields=[fieldname],
		filters=(filters or []) + [[fieldname, "is", "set"]],
		group_by=fieldname,
		order_by=f"{fieldname} asc",
		limit=0,
	)
	return sorted({row[fieldname] for row in rows if row.get(fieldname)}, key=lambda v: str(v).lower())
