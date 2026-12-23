"""Where the CRM's companies live, since the company merge (Stack + CRM, one table).

A company is a row of Stack's "Customers" table (CUST-####), which holds every CRM company and every Stack customer
(merge plan decision 1). The CRM's server code names the table and its name fields only through these constants, so
the file-scan guard (`test_company_merge.py`, decision 39) can refuse any old company table name or legal-name read
left behind.

    COMPANY_NAME_FIELD  the name the CRM shows and searches: the name Sales use (`sales_reference_name`)
    NICKNAME_FIELD      the short name, one field for both apps (decision 32)

The legal-name column of Customers is empty for a prospect; the CRM never shows or searches it except on the
company page's read-only line (decision 4).
"""

import frappe

COMPANY_DOCTYPE = "Customers"
COMPANY_NAME_FIELD = "sales_reference_name"
NICKNAME_FIELD = "customer_nickname"


def company_labels(company_ids) -> dict:
	"""{company ID: the name the CRM shows for it} for `company_ids`, in one query. A company's name is not secret, so
	every ID a person's records point at gets its name, even one whose company row they may not open."""
	company_ids = sorted({company_id for company_id in company_ids if company_id})
	if not company_ids:
		return {}
	rows = frappe.get_all(COMPANY_DOCTYPE, filters=[["name", "in", company_ids]], fields=["name", COMPANY_NAME_FIELD])
	return {row.name: row.get(COMPANY_NAME_FIELD) or row.name for row in rows}


def companies_whose_name_contains(text) -> list:
	"""IDs of the companies whose shown name contains `text` (case-insensitive), so a list of deals, tasks or contacts
	can be searched by company name: the record stores only the company's ID (CUST-####) since the merge."""
	text = (text or "").strip()
	if not text:
		return []
	escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
	return frappe.get_all(COMPANY_DOCTYPE, filters=[[COMPANY_NAME_FIELD, "like", f"%{escaped}%"]], pluck="name")


def company_filter_options(company_ids) -> list:
	"""A company filter's choices: each ID as the value, its shown name as the label (the ID itself when no company
	row has it), sorted by the label."""
	company_ids = sorted({company_id for company_id in company_ids if company_id})
	labels = company_labels(company_ids)
	return sorted(({"value": company_id, "label": labels.get(company_id, company_id)} for company_id in company_ids),
	              key=lambda option: option["label"].lower())
