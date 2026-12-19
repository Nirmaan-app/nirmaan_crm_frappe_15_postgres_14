# Copyright (c) 2024, Abhishek and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class CRMUsers(Document):
	def validate(self):
		self.set_full_name()
	
	def autoname(self):
		"""set name as Email Address"""
		self.email = self.email.strip().lower()
		self.name = self.email
	
	#REFER from frappe modules User doctype
	def set_full_name(self):
		self.full_name = " ".join(filter(None, [self.first_name, self.last_name]))

def create_user_profile(doc, method=None):
	if not frappe.db.exists("CRM Users", {"email": doc.email}):
		print(f"CRM User{doc.roles}")
		try:
			frappe.get_doc(doctype="CRM Users",
				 first_name=doc.first_name,
				 last_name=doc.last_name,
				 full_name=doc.full_name,
				 email=doc.email,
				 mobile_no=doc.mobile_no,
				 nirmaan_role_name=doc.role_profile_name).insert(ignore_permissions=True)
			frappe.db.commit()
		except Exception as e:	
			frappe.get_doc(doctype="CRM Users",
				 first_name=doc.first_name,
				 full_name=doc.full_name,
				 email=doc.email).insert(ignore_permissions=True)
			frappe.db.commit()
			

def on_user_update(doc, method=None):
	create_user_profile(doc)
	# The CRM role is NOT copied from the login's role profile any more: it is the CRM's own value, set
	# through My Team (update_crm_member_profile), and the role service gives its roles (role_service.py).
	# After the merge the login's profile is the person's Stack profile.
	if any(doc.has_value_changed(field) for field in ["first_name","last_name","full_name", "mobile_no"]):
		profile = frappe.get_doc("CRM Users", {"email": doc.email})
		profile.first_name = doc.first_name
		profile.last_name = doc.last_name
		profile.full_name = doc.full_name
		profile.mobile_no = doc.mobile_no
		profile.save(ignore_permissions=True)

# Creating infinite loop if enabled with nirmaan users controller on_trash function
def delete_user_profile(doc, method=None):
	exists = frappe.db.exists("CRM Users", {"email": doc.email})
	if exists:
		return frappe.get_doc("CRM Users", {"email": doc.email}).delete()
