"""Which site the CRM runs on: its own, or Stack's (the merge). One answer for the whole CRM.

On Stack's site the CRM reads people from Stack's Nirmaan Users (people.py), knows Stack's Admin (roles.py), and
guards /crm (www/crm.py). On its own site it behaves exactly as before. Decided 15 Dec 2026: the switch is
automatic, on the server only, so one CRM build runs on both sites.
"""

import frappe

STACK_APP = "nirmaan_stack"


def on_stack_site() -> bool:
    """True when Stack is installed on this site."""
    return STACK_APP in frappe.get_installed_apps()
