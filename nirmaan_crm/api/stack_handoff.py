"""Old CRM endpoints now hand off to Stack's CRM module (CRM into Stack, stage 6).

The old screens still call `nirmaan_crm.api.*` until stage 7 moves them into Stack; each such endpoint is one line
that calls its Stack twin through `frappe.call`, which passes only the arguments the twin takes. One live copy of
each endpoint: the logic is in `nirmaan_stack.api.crm`. These hand-offs are deleted with the old app (stage 9)."""

import frappe


def hand_off(stack_endpoint: str, kwargs: dict):
	return frappe.call(frappe.get_attr(stack_endpoint), **kwargs)
