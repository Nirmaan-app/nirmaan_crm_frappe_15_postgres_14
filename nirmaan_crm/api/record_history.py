"""A project's status history (the "Submission history" on a project page), for Admin and Estimations.

The page used to read Frappe's Version table directly, which only System Manager may read; the Estimations profiles
carried System Manager for that among other things. B1 (15 Dec 2026) took System Manager off them, because on Stack's
site it also opened all of Stack. This function gives the same history to the same people through the CRM's own roles,
and only for records the person may read.
"""

import frappe
from frappe import _

from nirmaan_crm.roles import sees_all_crm_records

#: The records whose history the project page shows.
HISTORY_DOCTYPES = ("CRM BOQ", "CRM Project Estimation")
VERSION_FIELDS = ["name", "owner", "creation", "data", "docname"]


@frappe.whitelist()
def get_record_history(doctype: str, names) -> list[dict]:
	"""Version rows of `names` (records of `doctype`), newest first. Sales are refused, as before (the page never asks
	for them); a record the person cannot read is left out."""
	if doctype not in HISTORY_DOCTYPES:
		frappe.throw(_("No history is kept here for {0}.").format(doctype), frappe.PermissionError)
	if not sees_all_crm_records():
		frappe.throw(_("Only Admin and Estimations see a project's history."), frappe.PermissionError)
	if isinstance(names, str):
		names = frappe.parse_json(names) if names.strip().startswith("[") else [names]
	# A record deleted since the page loaded is skipped, not an error for the whole history.
	readable = [name for name in (names or [])
				if frappe.db.exists(doctype, name) and frappe.has_permission(doctype, "read", doc=name)]
	if not readable:
		return []
	return frappe.get_all(
		"Version",
		filters={"ref_doctype": doctype, "docname": ["in", readable]},
		fields=VERSION_FIELDS,
		order_by="creation desc",
	)
