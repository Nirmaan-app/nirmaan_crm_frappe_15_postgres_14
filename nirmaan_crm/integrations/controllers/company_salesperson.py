"""The CRM's rules on a company's salesperson, run on Stack's `Customers` table (company merge decision 22).

Since the merge a CRM company is a Customers row, so these rules hook into that table from this app's hooks.py, the
way they ran from the pre-merge company table's controller:

    assign_creating_salesperson     a CRM Sales user who creates a company becomes its salesperson; anyone else
                                    (a Stack user, an Admin) leaves it unassigned
    hand_over_records_on_change     when the salesperson changes, the old salesperson's deals, tasks and contacts of
                                    that company move to the new one; records given to someone else stay

The duplicate check is Stack's (customers.py), not the CRM's.
"""

import frappe

from nirmaan_crm.people import get_crm_role

SALES_PROFILE = "CRM Sales User Profile"
# The company's records that carry their own salesperson, and are seen by it.
RECORDS_WITH_A_SALESPERSON = ("CRM BOQ", "CRM Task", "CRM Contacts")


def _crm_role(user):
	"""The CRM role of `user`, or None for someone with no CRM record (a Stack-only person)."""
	try:
		return get_crm_role(user)
	except frappe.DoesNotExistError:
		return None


def assign_creating_salesperson(doc, method=None):
	"""before_insert: a company a CRM Sales user creates is theirs."""
	user = frappe.session.user
	if user != "Administrator" and _crm_role(user) == SALES_PROFILE:
		doc.assigned_sales = doc.owner


def hand_over_records_on_change(doc, method=None):
	"""on_update: when the salesperson changes, move the OLD salesperson's records of this company to the new one.

	A direct UPDATE of `assigned_sales` only, with `modified` left alone: no record's save runs again, so nothing
	cascades back here, and an edit that leaves the salesperson alone (any Stack edit) changes no CRM record.
	"""
	before = doc.get_doc_before_save()
	if not before:
		return  # a new company: nobody to hand over from
	old = (before.assigned_sales or "").strip()
	new = (doc.assigned_sales or "").strip()
	if not old or old == new:
		return
	for doctype in RECORDS_WITH_A_SALESPERSON:
		frappe.db.set_value(doctype, {"company": doc.name, "assigned_sales": old}, "assigned_sales", new,
		                    update_modified=False)
