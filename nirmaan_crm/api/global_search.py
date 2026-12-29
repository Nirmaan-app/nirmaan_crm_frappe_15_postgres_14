"""Hand-off to Stack (stage 6): nirmaan_stack.api.crm.search (which ignores any role sent by the browser)."""
import frappe

from nirmaan_crm.api.stack_handoff import hand_off


@frappe.whitelist()
def global_search(**kwargs):
	return hand_off("nirmaan_stack.api.crm.search.global_search", kwargs)
