"""Hand-off to Stack (stage 6): nirmaan_stack.api.crm.companies."""
import frappe

from nirmaan_crm.api.stack_handoff import hand_off


@frappe.whitelist()
def get_companies_list(**kwargs):
	return hand_off("nirmaan_stack.api.crm.companies.get_companies_list", kwargs)


@frappe.whitelist()
def get_company_filter_options(**kwargs):
	return hand_off("nirmaan_stack.api.crm.companies.get_company_filter_options", kwargs)
