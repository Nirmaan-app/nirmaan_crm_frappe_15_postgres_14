"""Hand-off to Stack (stage 6): nirmaan_stack.api.crm.tasks."""
import frappe

from nirmaan_crm.api.stack_handoff import hand_off


@frappe.whitelist()
def get_sales_tasks(**kwargs):
	return hand_off("nirmaan_stack.api.crm.tasks.get_sales_tasks", kwargs)
