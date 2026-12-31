"""Hand-off to Stack (stage 6): nirmaan_stack.api.crm.projects."""
import frappe

from nirmaan_crm.api.stack_handoff import hand_off


@frappe.whitelist()
def get_projects_list(**kwargs):
	return hand_off("nirmaan_stack.api.crm.projects.get_crm_projects_list", kwargs)


@frappe.whitelist()
def get_project_filter_options(**kwargs):
	return hand_off("nirmaan_stack.api.crm.projects.get_crm_project_filter_options", kwargs)
