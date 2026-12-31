"""Hand-off to Stack (stage 6): nirmaan_stack.api.crm.reports.cohort."""
import frappe

from nirmaan_crm.api.stack_handoff import hand_off


@frappe.whitelist()
def get_sales_cohort_report(**kwargs):
	return hand_off("nirmaan_stack.api.crm.reports.cohort.get_sales_cohort_report", kwargs)
