"""The CRM's page: `/crm` and every `/crm/...` address (`hooks.website_route_rules`).

The CRM runs on Stack's site (the merge, plan step 2.6; its own site retired in release B). This is its door,
checked on the server before the app loads:

- a visitor who is not signed in goes to Stack's sign-in page (one sign-in for both apps; Stack then sends each
  person to their app);
- a signed-in person without CRM access goes to Stack's screens;
- a signed-in person with CRM access who opens `/crm/login` goes to the CRM's home.

The page also tells the app it is on Stack's site (`window.crm_on_stack`), for the moves the app makes by itself
(after sign-out it opens Stack's sign-in without asking the server). Only the local development server, which does
not fill that in, shows the CRM's own sign-in screen.
"""

import frappe

from nirmaan_crm.people import has_crm_access

no_cache = 1  # the answer depends on who is asking

STACK_HOME = "/frontend"
STACK_LOGIN = "/frontend/login"
CRM_HOME = "/crm"
CRM_LOGIN = "/crm/login"


def door(user: str, path: str) -> str | None:
    """Where to send `user` who opened `path`, or None to open the CRM."""
    if not user or user == "Guest":
        return STACK_LOGIN
    if not has_crm_access(user):
        return STACK_HOME
    if (path or "").rstrip("/") == CRM_LOGIN:
        return CRM_HOME
    return None


def get_context(context):
    path = frappe.request.path if getattr(frappe.local, "request", None) else CRM_HOME
    target = door(frappe.session.user, path)
    if target:
        frappe.local.flags.redirect_location = target
        raise frappe.Redirect
    context.on_stack = 1  # the CRM runs only on Stack's site since the company merge (release B)
