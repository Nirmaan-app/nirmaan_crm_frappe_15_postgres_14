"""Retired (stage 6): a CRM person's role is their Stack role profile, changed by a user admin on the Users page."""
import frappe


@frappe.whitelist(methods=["POST"])
def update_crm_member_profile(**kwargs):
	frappe.throw("Add people and change their roles on the Users page.", frappe.PermissionError)
