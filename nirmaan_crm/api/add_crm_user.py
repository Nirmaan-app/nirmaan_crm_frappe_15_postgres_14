"""Retired (stage 6): CRM people are Stack logins; a user admin adds them on Stack's Users page."""
import frappe


@frappe.whitelist(methods=["POST"])
def create_crm_user(**kwargs):
	frappe.throw("Add people and change their roles on the Users page.", frappe.PermissionError)
