# in apps/nirmaan_crm/nirmaan_crm/api.py

import frappe
from frappe.utils import random_string

from nirmaan_crm.people import crm_member_for, set_crm_role
from nirmaan_crm.roles import is_admin

# This decorator is crucial. It exposes the function as a public API endpoint.
@frappe.whitelist()
def create_crm_user(email, first_name, last_name, role_profile_name,mobile_no):
    """
    Creates a new System User and assigns a Role Profile.
    Only users with the 'Nirmaan Admin User' role can call this.
    """
    # 1. SECURITY: Check if the currently logged-in user has the required role.
    # This is the most important part.
    if not is_admin():
        frappe.throw("You do not have permission to create new users.", frappe.PermissionError)

    # 2. VALIDATION: Check if the user already exists.
    if frappe.db.exists("User", email):
        frappe.throw(f"User with email '{email}' already exists.")

    try:
        # 3. CREATE THE USER DOCUMENT: Create a new User doc in memory.
        # The CRM role is set through set_crm_role (people.py), which also decides whether the login's
        # role profile is written (yes on the CRM's own site; no on Stack's site, where it is the Stack profile).
        new_user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "mobile_no": mobile_no,
            "send_welcome_email": True,
            # Frappe will generate and send a password reset link in the welcome email.
        })

        # 4. The CRM people record is created here, with the role, BEFORE the login, so the role service
        # gives the CRM roles as the login is created. This is the only place a CRM record is created: the
        # User hooks that copied every new login into the CRM's people table are removed (they would copy all
        # of Stack's logins once the CRM shares Stack's site).
        crm_member = crm_member_for(email.strip().lower(), create=True)
        crm_member.update({
            "first_name": first_name,
            "last_name": last_name,
            "email": email.strip().lower(),
            "mobile_no": mobile_no,
        })

        # 5. SAVE both, CRM record first. ignore_permissions: the Admin might not have direct permission
        # on the User doctype, but this whitelisted function acts as a secure, trusted gateway.
        # If the login cannot be created, the request fails and the CRM record is rolled back with it.
        set_crm_role(new_user, role_profile_name, crm_member)

        return {
            "status": "success",
            "message": f"Successfully created user '{email}'. A welcome email has been sent."
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "CRM User Creation Failed")
        frappe.throw(f"An error occurred while creating the user: {e}")