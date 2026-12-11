"""
Date column filters for server-side paginated list endpoints.

The frontend date filter sends {operator, value} (see DateFilterValue in
crm/src/components/table/data-table-date-filter.tsx). These helpers turn that
into a date range, Frappe filters, or a Python-side check.
"""

from datetime import date, timedelta

from frappe.utils import getdate, nowdate


def _start_of_week(day):
	"""Sunday on or before `day` (the frontend's weeks start on Sunday, JS getDay() == 0)."""
	return day - timedelta(days=(day.weekday() + 1) % 7)


def _last_day_of_month(year, month):
	if month == 12:
		return date(year, 12, 31)
	return date(year, month + 1, 1) - timedelta(days=1)


def date_range_for_timespan(timespan, today=None):
	"""Translate a preset like 'last 30 days' into an inclusive (start, end) date range.

	Mirrors dateRangeFilterFn in crm/src/components/table/utils/table-filters.ts.
	Returns None for an unknown preset.
	"""
	today = today or getdate(nowdate())
	if timespan == "today":
		return today, today
	if timespan == "yesterday":
		yesterday = today - timedelta(days=1)
		return yesterday, yesterday
	if timespan == "this week":
		week_start = _start_of_week(today)
		return week_start, week_start + timedelta(days=6)
	if timespan == "last week":
		week_start = _start_of_week(today) - timedelta(days=7)
		return week_start, week_start + timedelta(days=6)
	if timespan == "this month":
		return date(today.year, today.month, 1), _last_day_of_month(today.year, today.month)
	if timespan == "last month":
		last_day_prev_month = date(today.year, today.month, 1) - timedelta(days=1)
		return date(last_day_prev_month.year, last_day_prev_month.month, 1), last_day_prev_month
	if timespan in ("this quarter", "last quarter"):
		quarter_start_month = (today.month - 1) // 3 * 3 + 1
		year = today.year
		if timespan == "last quarter":
			quarter_start_month -= 3
			if quarter_start_month < 1:
				quarter_start_month += 12
				year -= 1
		return date(year, quarter_start_month, 1), _last_day_of_month(year, quarter_start_month + 2)
	if timespan == "this year":
		return date(today.year, 1, 1), date(today.year, 12, 31)
	if timespan == "last year":
		return date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)
	days_back = {
		"last 7 days": 6,
		"last 14 days": 13,
		"last 30 days": 29,
		"last 90 days": 89,
		"last 6 months": 179,
	}.get(timespan)
	if days_back is not None:
		return today - timedelta(days=days_back), today
	return None


def date_range_from_filter(date_filter):
	"""Convert a date column filter ({operator, value}) into an inclusive (start, end) range.

	Either bound may be None (open-ended). Returns None if the filter is invalid.
	"""
	if not isinstance(date_filter, dict):
		return None
	operator = date_filter.get("operator")
	value = date_filter.get("value")
	try:
		if operator == "Is" and isinstance(value, str):
			day = getdate(value)
			return day, day
		if operator == "Between" and isinstance(value, list) and len(value) == 2:
			return getdate(value[0]), getdate(value[1])
		if operator == "<=" and isinstance(value, str):
			return None, getdate(value)
		if operator == ">=" and isinstance(value, str):
			return getdate(value), None
		if operator == "Timespan" and isinstance(value, str):
			return date_range_for_timespan(value)
	except Exception:
		return None
	return None


def build_date_range_filters(fieldname, date_filter, is_datetime=False):
	"""Frappe filters restricting a Date or Datetime column to the range described by `date_filter`."""
	date_range = date_range_from_filter(date_filter)
	if not date_range:
		return []
	start, end = date_range
	filters = []
	if start:
		filters.append([fieldname, ">=", f"{start} 00:00:00" if is_datetime else str(start)])
	if end:
		filters.append([fieldname, "<=", f"{end} 23:59:59.999999" if is_datetime else str(end)])
	return filters


def matches_date_filter(value, date_filter):
	"""Python-side check of a date against a date column filter.

	Used for computed date columns that are not stored in the database.
	"""
	date_range = date_range_from_filter(date_filter)
	if not date_range:
		return True
	if not value:
		return False
	day = getdate(value)
	start, end = date_range
	if start and day < start:
		return False
	if end and day > end:
		return False
	return True
