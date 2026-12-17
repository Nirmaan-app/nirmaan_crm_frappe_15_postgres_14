import frappe

from nirmaan_crm.people import crm_member_for, set_crm_role
from nirmaan_crm.roles import ADMIN_PROFILE, is_admin


ALLOWED_ROLE_PROFILES = {
    "CRM Sales User Profile",
    "CRM Estimations User Profile",
    "CRM Estimations Lead Profile",
    ADMIN_PROFILE,
}


def _require_admin_access():
    # Admin only. System Manager used to be let in too, and the Estimations profiles carried it, so an estimator
    # could make anyone (themselves included) an Admin (QA case API-CALL-004; B1, 15 Dec 2026).
    if is_admin():
        return
    frappe.throw(
        "You do not have permission to update team members.",
        frappe.PermissionError,
    )


@frappe.whitelist(allow_guest=False)
def update_crm_member_profile(
    user_id,
    first_name=None,
    last_name=None,
    mobile_no=None,
    role_profile_name=None,
):
    """Admin-only profile update endpoint for My Team edit flow."""
    _require_admin_access()

    if not user_id:
        frappe.throw("User ID is required.")

    if not frappe.db.exists("User", user_id):
        frappe.throw(f"User '{user_id}' does not exist.")

    first_name = (first_name or "").strip()
    last_name = (last_name or "").strip()
    mobile_no = (mobile_no or "").strip()
    role_profile_name = (role_profile_name or "").strip()

    if not first_name or len(first_name) < 2:
        frappe.throw("First Name is required and must be at least 2 characters.")

    if role_profile_name not in ALLOWED_ROLE_PROFILES:
        frappe.throw("Invalid designation selected.")

    if mobile_no and (not mobile_no.isdigit() or len(mobile_no) != 10):
        frappe.throw("Mobile Number must be exactly 10 digits.")

    user_doc = frappe.get_doc("User", user_id)
    user_doc.first_name = first_name
    user_doc.last_name = last_name
    user_doc.mobile_no = mobile_no

    crm_member = crm_member_for(user_doc.email)
    if crm_member:
        crm_member.first_name = first_name
        crm_member.last_name = last_name
        crm_member.full_name = " ".join(filter(None, [first_name, last_name]))
        crm_member.mobile_no = mobile_no

    # Saves the CRM record first, then the login (see set_crm_role in people.py for why, and for when the
    # login's role profile is written).
    set_crm_role(user_doc, role_profile_name, crm_member)

    return {
        "status": "success",
        "message": f"Updated profile for '{user_id}'.",
    }
