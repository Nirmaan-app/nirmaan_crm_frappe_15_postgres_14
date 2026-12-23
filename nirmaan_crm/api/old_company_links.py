"""Old company links (company merge decision 16).

Before the merge a CRM company's ID was its name (`/companies/company?id=Arka Turnkey`). Since the merge it is a CUST
number, so links saved in bookmarks, chats and notes still carry the old name. The company page asks here what such a
link meant:

    1. the company whose `legacy_crm_id` is that old name (the merge script stores it on every CRM company)
    2. else the companies whose name key (Stack's `name_key`, the one the duplicate check uses) equals the old name's,
       which finds the surviving row of a merged duplicate pair, e.g. "Sls design pvt ltd" -> "SLS Design"

One match: the page opens it. Several: the page lists them. None: "Company not found".
"""

import frappe

from nirmaan_crm.companies import COMPANY_DOCTYPE, COMPANY_NAME_FIELD

MATCH_FIELDS = ["name", COMPANY_NAME_FIELD, "company_city"]
MAX_MATCHES = 10


@frappe.whitelist()
def find_company_for_old_link(old_id=None) -> list:
	"""The companies an old company link meant, best first (see the module docstring). Needs read access to
	companies; the answer names only companies, which everyone with that access may see."""
	frappe.has_permission(COMPANY_DOCTYPE, "read", throw=True)
	old_id = (old_id or "").strip()
	if not old_id:
		return []
	by_old_id = frappe.get_all(COMPANY_DOCTYPE, filters={"legacy_crm_id": old_id}, fields=MATCH_FIELDS, limit=1)
	if by_old_id:
		return by_old_id
	from nirmaan_stack.services.customer_name_key import name_key  # Stack is always installed with the CRM

	key = name_key(old_id)
	if not key:
		return []  # a name of only endings ("Pvt Ltd") says nothing
	return frappe.get_all(COMPANY_DOCTYPE, filters={"name_key": key}, fields=MATCH_FIELDS,
	                      order_by=f"{COMPANY_NAME_FIELD} asc", limit=MAX_MATCHES)
