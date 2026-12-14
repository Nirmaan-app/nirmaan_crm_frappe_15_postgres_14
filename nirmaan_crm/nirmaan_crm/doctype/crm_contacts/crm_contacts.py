# Copyright (c) 2025, Abhishek Kumar and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from nirmaan_crm.people import get_crm_role


class CRMContacts(Document):
	def before_insert(self):
		user = frappe.session.user
		if user == "Administrator":
			pass
		else:
			role_profile = get_crm_role(user)
			if role_profile == "CRM Sales User Profile":
				self.assigned_sales = self.owner
			else:
				pass
		
