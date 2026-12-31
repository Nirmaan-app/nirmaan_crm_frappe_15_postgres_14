"""Hand-off to Stack (stage 6): nirmaan_stack.api.crm.team."""
import frappe

from nirmaan_crm.api.stack_handoff import hand_off


@frappe.whitelist()
def get_sales_performance_metrics(**kwargs):
	return hand_off("nirmaan_stack.api.crm.team.get_sales_performance_metrics", kwargs)
