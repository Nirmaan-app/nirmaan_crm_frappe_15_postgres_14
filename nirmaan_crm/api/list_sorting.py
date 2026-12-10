"""
Server-side sorting that reproduces the order the frontend table (TanStack Table v8)
produced when it sorted in the browser, so moving sorting to the backend does not
change what users see.

TanStack's behaviour reproduced here:
  * text is compared case-insensitively with "natural" number handling
    ("Company 3" before "Company 24"), via its `alphanumeric` sorting function;
  * empty values become "" and therefore come first ascending, last descending;
  * numbers are compared numerically;
  * ties keep the incoming order in both directions (TanStack falls back to the
    original row index), so callers must pass rows in the table's default order.
"""

import re
from datetime import date, datetime
from functools import cmp_to_key

_DIGIT_RUN = re.compile(r"([0-9]+)")


def _table_text(value):
	"""The lowercased string the browser compared: the value as serialised to JSON, None -> ''."""
	if value is None:
		return ""
	if isinstance(value, datetime):
		return str(value).lower()  # Frappe serialises datetimes with str()
	if isinstance(value, date):
		return value.isoformat()
	return str(value).lower()


def _alphanumeric_parts(text):
	"""Split into alternating text and digit-run chunks, dropping empty chunks."""
	return [part for part in _DIGIT_RUN.split(text) if part]


def _compare_alphanumeric_parts(a_parts, b_parts):
	"""Port of TanStack's compareAlphanumeric (table-core/src/sortingFns.ts)."""
	for a_part, b_part in zip(a_parts, b_parts):
		a_is_number = a_part.isascii() and a_part.isdigit()
		b_is_number = b_part.isascii() and b_part.isdigit()
		if not a_is_number and not b_is_number:
			if a_part != b_part:
				return 1 if a_part > b_part else -1
			continue
		if a_is_number != b_is_number:
			# A text chunk sorts before a number chunk.
			return -1 if not a_is_number else 1
		a_number, b_number = int(a_part), int(b_part)
		if a_number != b_number:
			return 1 if a_number > b_number else -1
	return len(a_parts) - len(b_parts)


def sort_rows_like_table(rows, key, order, numeric=False):
	"""Sort `rows` (dicts) by `key` exactly like the frontend table did.

	`numeric=True` compares numbers, treating empty values as 0 (used for computed
	numeric columns such as BOQ counts and project value). Rows that compare equal keep
	their incoming order, in both directions.
	"""
	descending = order == "desc"
	if numeric:
		return sorted(rows, key=lambda row: row.get(key) or 0, reverse=descending)

	parts_by_row_id = {id(row): _alphanumeric_parts(_table_text(row.get(key))) for row in rows}
	compare = cmp_to_key(
		lambda a, b: _compare_alphanumeric_parts(parts_by_row_id[id(a)], parts_by_row_id[id(b)])
	)
	# Python's sort is stable, also with reverse=True, which matches TanStack's tie handling.
	return sorted(rows, key=compare, reverse=descending)
