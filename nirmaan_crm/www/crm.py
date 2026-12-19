"""The CRM's page: `/crm` and every `/crm/...` address (`hooks.website_route_rules`).

On Stack's site (the merge, plan step 2.6) this is the CRM's door, checked on the server before the app loads:

- a visitor who is not signed in goes to Stack's sign-in page (one sign-in for both apps; Stack then sends each
  person to their app);
- a signed-in person without CRM access goes to Stack's screens;
- a signed-in person with CRM access who opens `/crm/login` goes to the CRM's home.

On the CRM's own site nothing changes: the door stays open, and the CRM's own sign-in page is used.
The page also tells the app which site it is on (`window.crm_on_stack`), for the moves the app makes by itself
(after sign-out it opens its sign-in route without asking the server).
"""

import frappe

from nirmaan_crm.people import has_crm_access
from nirmaan_crm.site import on_stack_site

no_cache = 1  # the answer depends on who is asking

STACK_HOME = "/frontend"
STACK_LOGIN = "/frontend/login"
CRM_HOME = "/crm"
CRM_LOGIN = "/crm/login"


def door(user: str, path: str, on_stack: bool) -> str | None:
    """Where to send `user` who opened `path`, or None to open the CRM."""
    if not on_stack:
        return None
    if not user or user == "Guest":
        return STACK_LOGIN
    if not has_crm_access(user):
        return STACK_HOME
    if (path or "").rstrip("/") == CRM_LOGIN:
        return CRM_HOME
    return None


def get_context(context):
    on_stack = on_stack_site()
    path = frappe.request.path if getattr(frappe.local, "request", None) else CRM_HOME
    target = door(frappe.session.user, path, on_stack)
    if target:
        frappe.local.flags.redirect_location = target
        raise frappe.Redirect
    context.on_stack = 1 if on_stack else 0
