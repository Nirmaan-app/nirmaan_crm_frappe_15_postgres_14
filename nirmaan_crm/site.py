"""Whether Stack is installed on this site.

The CRM runs only on Stack's site since the company merge's release B, so no CRM code branches on this any more. It
stays because the patch remove_system_manager_from_estimations calls it (patches already shipped are never edited).
"""

import frappe

STACK_APP = "nirmaan_stack"


def on_stack_site() -> bool:
    """True when Stack is installed on this site."""
    return STACK_APP in frappe.get_installed_apps()
