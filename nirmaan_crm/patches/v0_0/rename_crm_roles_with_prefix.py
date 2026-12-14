"""Rename the CRM's roles and role profiles from "Nirmaan ..." to "CRM ...".

Why: after the merge the CRM runs on Stack's site, and Stack names its own roles "Nirmaan ...". A "CRM" prefix
keeps the two apart, so each app's fixture export takes only its own roles, and people can tell at a glance
which app a role belongs to. Access does not change: every person keeps the same roles under the new names.

The Admin role and profile ("Nirmaan Admin User", "Nirmaan Admin User Profile") are left as they are: they
are retired when the CRM moves to Stack's Admin profile.

Runs before doctypes and fixtures sync (pre_model_sync), so the synced permission rules and fixtures, which
already use the new names, find the renamed records in place. Safe to run twice: each rename is skipped
once the new name exists.
"""

import frappe

ROLE_RENAMES = [
	("Nirmaan Sales User", "CRM Sales User"),
	("Nirmaan Estimations User", "CRM Estimations User"),
	# Roles named like the profiles. Nobody holds them; CRM BOQ Package lists them in its permissions.
	("Nirmaan Sales User Profile", "CRM Sales User Profile"),
	("Nirmaan Estimations User Profile", "CRM Estimations User Profile"),
	("Nirmaan Estimations Lead Profile", "CRM Estimations Lead Profile"),
]

PROFILE_RENAMES = [
	("Nirmaan Sales User Profile", "CRM Sales User Profile"),
	("Nirmaan Estimations User Profile", "CRM Estimations User Profile"),
	("Nirmaan Estimations Lead Profile", "CRM Estimations Lead Profile"),
]


def _rename(doctype, old, new):
	if not frappe.db.exists(doctype, old) or frappe.db.exists(doctype, new):
		return False
	# rename_doc also updates every link to the record: role assignments on logins and profiles,
	# table permission rules (standard and custom), and each login's role profile.
	frappe.rename_doc(doctype, old, new, force=True, show_alert=False)
	return True


def execute():
	for old, new in ROLE_RENAMES:
		# Role is named from role_name, which rename_doc updates itself.
		_rename("Role", old, new)

	for old, new in PROFILE_RENAMES:
		if _rename("Role Profile", old, new):
			# Role Profile is named from role_profile without the "field:" form, so rename_doc leaves it.
			frappe.db.set_value("Role Profile", new, "role_profile", new, update_modified=False)

	# CRM Users keeps a plain-text copy of the profile name, which rename_doc does not see.
	for old, new in PROFILE_RENAMES:
		frappe.db.sql(
			'update "tabCRM Users" set nirmaan_role_name = %s where nirmaan_role_name = %s',
			(new, old),
		)

	frappe.clear_cache()
