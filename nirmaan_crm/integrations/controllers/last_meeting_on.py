import frappe

from nirmaan_crm.companies import COMPANY_DOCTYPE

def on_meeting_update(doc, method):
    """
    This function is triggered by the 'on_update' hook for the CRM Task doctype.
    If a task's status is changed to 'Completed', it updates the 'last_meeting'
    date on the linked Contact and Company documents.
    """
    doc_before_save = doc.get_doc_before_save()
    if not doc_before_save or doc.type != "In Person Meeting":
        return

    if doc.status == "Completed" and doc_before_save.status != "Completed":
        
        # --- USE f-string print FOR DEBUGGING ---
        print(f"--- Task Completed Hook ---")
        print(f"Task '{doc.name}' status changed to Completed. Attempting to update last_meeting.")
        if doc.company:
            # Written straight to the row, not by saving the company: a company is Stack's Customers row since the
            # merge, and a save would run Stack's checks and the CRM's hooks for a meeting date (decision 22).
            frappe.db.set_value(COMPANY_DOCTYPE, doc.company, "last_meeting", doc.start_date, update_modified=False)

        if doc.contact:
            try:
                contact = frappe.get_doc("CRM Contacts", doc.contact)
                contact.last_meeting = doc.start_date
                contact.save(ignore_permissions=True)
                
                print(f"Successfully updated last_meeting for Contact '{contact.name}'.")

            except Exception:
                print(f"ERROR: Failed to update Contact '{doc.contact}' for Task '{doc.name}'.")
                frappe.log_error(frappe.get_traceback(), "Task Completed Hook Error")