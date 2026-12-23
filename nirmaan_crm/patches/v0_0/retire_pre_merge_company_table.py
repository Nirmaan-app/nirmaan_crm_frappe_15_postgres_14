"""Release B, step B3 of the company merge: remove the CRM's pre-merge company table (decisions 29 and 36).

Since the merge every CRM company is a row of Stack's Customers (nirmaan_stack/services/company_merge), and nothing in
the CRM reads the old table. It is dropped only when the merge has carried every old company over:

    carried     a Customers row holds its old name in legacy_crm_id (pairs and CRM-only companies)
    merged in   a duplicate merged into another company: no deal, task or contact still points at it, and a carried
                company has the same name key

Any other old company means the merge has not run (or not fully): the patch stops the upgrade and lists them, and
nothing is dropped. The records of companies deleted before the merge (Deleted Document, their history) stay.
"""

import frappe

OLD_TABLE = "CRM Company"
CUSTOMERS = "Customers"
LINKED_RECORDS = (("CRM BOQ", "company"), ("CRM Task", "company"), ("CRM Contacts", "company"))


def companies_not_merged(old_companies: list) -> list:
	"""The old companies (dicts with `name` and `company_name`) the merge did not carry over, sorted."""
	from nirmaan_stack.services.customer_name_key import name_key  # Stack is always installed with the CRM

	names = [company["name"] for company in old_companies]
	if not names:
		return []
	carried = set(frappe.get_all(CUSTOMERS, filters={"legacy_crm_id": ["in", names]}, pluck="legacy_crm_id"))
	still_linked = set()
	for doctype, field in LINKED_RECORDS:
		still_linked |= set(frappe.get_all(doctype, filters={field: ["in", names]}, pluck=field, distinct=True))
	carried_keys = set(frappe.get_all(CUSTOMERS, filters={"legacy_crm_id": ["is", "set"]}, pluck="name_key"))
	return sorted(
		company["name"] for company in old_companies
		if company["name"] not in carried
		and (company["name"] in still_linked or name_key(company["company_name"]) not in carried_keys)
	)


def execute():
	if not frappe.db.table_exists(OLD_TABLE):
		return
	# Read from the table itself: the DocType record may already be gone (a run stopped half-way).
	old_companies = frappe.db.sql(f'select name, company_name from "tab{OLD_TABLE}"', as_dict=True)
	not_merged = companies_not_merged(old_companies)
	if not_merged:
		frappe.throw(
			f"The company merge has not carried {len(not_merged)} old CRM companies into Customers (for example: "
			f"{', '.join(not_merged[:5])}). Run the merge script first; the old table was not removed."
		)
	if frappe.db.exists("DocType", OLD_TABLE):
		frappe.delete_doc("DocType", OLD_TABLE, force=True, ignore_permissions=True)
	# delete_doc keeps a DocType's table during a migrate; the old companies live on in backups and in Customers.
	frappe.db.sql_ddl(f'drop table if exists "tab{OLD_TABLE}"')
