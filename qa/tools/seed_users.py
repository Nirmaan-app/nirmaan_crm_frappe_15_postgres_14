"""Create (or remove) the QA test logins, one per CRM role.

Runs INSIDE the Frappe container, against the site under test:

    docker exec -w /workspace/development/crm-bench/sites nirmaan-dev-frappe-1 \
        ../env/bin/python /workspace/development/crm-bench/apps/nirmaan_crm/qa/tools/seed_users.py \
        --site crm.localhost --config ../apps/nirmaan_crm/qa/config/env.before.yaml

    add --teardown to delete the QA users and every record they created.

The role a QA user gets comes from the `roles:` map in the env config, so the
same script seeds the "before" CRM (Nirmaan ... Profile) and, with
env.after.yaml, the merged site (CRM ... profiles). After the merge, people
live in Stack's Nirmaan Users table: set `after_merge.user_table` in the
config and the script fills crm_profile there instead of relying on the old
User -> CRM Users hook.
"""
import argparse
import os
import sys

import yaml

import frappe
from frappe.utils.password import update_password

QA_DOCTYPES_OWNED = [  # deleted on teardown, children first
    "CRM Task",
    "CRM Note",
    "CRM Project Estimation",
    "CRM BOQ",
    "CRM Contacts",
    "CRM Company",
]


def load_cfg(path):
    with open(path) as fh:
        return yaml.safe_load(fh)


def _env_file_password():
    """QA_PASSWORD=<pw> from qa/.env (git-ignored), next to this tools/ folder."""
    env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(env_file):
        for line in open(env_file):
            if line.strip().startswith("QA_PASSWORD="):
                return line.split("=", 1)[1].strip().strip("'\"")
    return None


def seed(cfg):
    pwd = os.environ.get("QA_PASSWORD") or _env_file_password() or (cfg.get("auth") or {}).get("password")
    if not pwd:
        sys.exit("no qa password: set QA_PASSWORD or add QA_PASSWORD=<pw> to qa/.env")
    after = cfg.get("after_merge") or {}
    for key, user in cfg["users"].items():
        email = user["email"]
        profile = cfg["roles"].get(user["role"]) if user.get("role") else None
        if frappe.db.exists("User", email):
            doc = frappe.get_doc("User", email)
        else:
            doc = frappe.new_doc("User")
            doc.email = email
            doc.first_name = user.get("first_name", "QA")
            doc.last_name = user.get("last_name", key)
            doc.send_welcome_email = 0
        doc.enabled = 1
        doc.mobile_no = user.get("mobile_no")
        if not after.get("user_table"):
            # before merge: the CRM profile IS the login's role profile
            doc.role_profile_name = profile
        elif user.get("stack_role_profile"):
            # after merge: the login's role profile belongs to Stack
            doc.role_profile_name = user["stack_role_profile"]
        if not after.get("user_table") and not frappe.db.exists("CRM Users", email):
            # before merge: the CRM no longer copies new logins into CRM Users (hooks removed), so seed the
            # CRM record here, before the login is saved, as the CRM's own Add does (people.set_crm_role)
            frappe.get_doc({"doctype": "CRM Users", "email": email, "first_name": doc.first_name,
                            "last_name": doc.last_name, "mobile_no": doc.mobile_no,
                            "nirmaan_role_name": profile}).insert(ignore_permissions=True)
        doc.flags.ignore_permissions = True
        doc.save() if not doc.is_new() else doc.insert()
        update_password(email, pwd)

        if after.get("user_table"):
            # after merge: Stack's people table carries crm_profile
            table = after["user_table"]
            field = after.get("crm_profile_field", "crm_profile")
            if frappe.db.exists(table, email):
                # saved through Frappe: Stack sets the "uses CRM" flag and the CRM's hook gives the CRM roles
                record = frappe.get_doc(table, email)
                record.set(field, profile)
                record.save(ignore_permissions=True)
        elif frappe.db.exists("CRM Users", email):
            # before merge: keep the CRM role in step with the profile (the login hook used to copy it)
            frappe.db.set_value("CRM Users", email, "nirmaan_role_name", profile)
            # user_role_override lets a case seed a broken profile
            override = user.get("crm_users_role_override", "__keep__")
            if override != "__keep__":
                frappe.db.set_value("CRM Users", email, "nirmaan_role_name", override)
        print(f"seeded {key:<12} {email:<32} profile={profile}")
    frappe.db.commit()


def teardown(cfg):
    emails = [u["email"] for u in cfg["users"].values()]
    prefix = cfg.get("data_prefix", "QA-")
    for dt in QA_DOCTYPES_OWNED:
        if not frappe.db.exists("DocType", dt):
            continue
        names = set(frappe.get_all(dt, filters={"owner": ["in", emails]}, pluck="name"))
        title = {"CRM Company": "company_name", "CRM BOQ": "boq_name", "CRM Contacts": "first_name"}.get(dt)
        if title:
            names |= set(frappe.get_all(dt, filters={title: ["like", f"{prefix}%"]}, pluck="name"))
        for n in names:
            frappe.delete_doc(dt, n, ignore_permissions=True, force=True)
        print(f"removed {len(names):>4} {dt}")
    for e in emails:
        for dt in ("CRM Users", "User"):
            if frappe.db.exists(dt, e):
                frappe.delete_doc(dt, e, ignore_permissions=True, force=True)
        print(f"removed user {e}")
    frappe.db.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--teardown", action="store_true")
    a = ap.parse_args()
    cfg = load_cfg(a.config)
    frappe.init(site=a.site, sites_path=os.getcwd())
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        teardown(cfg) if a.teardown else seed(cfg)
    finally:
        frappe.destroy()


if __name__ == "__main__":
    sys.exit(main())
