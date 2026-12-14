"""Snapshot what every REAL CRM user can see, for the data-migration check (plan: "record counts
match the old CRM"). Runs INSIDE the Frappe container; no passwords needed (uses frappe.set_user).

    # before (old CRM site)
    docker exec -w /workspace/development/crm-bench/sites nirmaan-dev-frappe-1 ../env/bin/python \
      ../apps/nirmaan_crm/qa/tools/access_snapshot.py --site crm.localhost \
      --people-table "CRM Users" --role-field nirmaan_role_name --out ../apps/nirmaan_crm/qa/results/snapshot.before.json

    # after (merged site) - same command against the merged bench with the new names
    ... --site <merged> --people-table "Nirmaan Users" --role-field crm_profile --out .../snapshot.after.json

    # compare (on the host)
    python3 tools/access_snapshot.py --compare results/snapshot.before.json results/snapshot.after.json

Per user: CRM role, list counts per CRM doctype as that user, and a checksum of the visible names,
so a changed SET of visible records is caught even when the count is equal.
"""
import argparse
import hashlib
import json
import os
import sys

DOCTYPES = ["CRM Company", "CRM Contacts", "CRM BOQ", "CRM Task", "CRM Project Estimation", "CRM Note",
            "CRM BOQ Package", "CRM Company Type"]
ROLE_MAP = {  # profile name -> logical role; old names kept so older snapshots still read
    "Nirmaan Admin User Profile": "admin", "Nirmaan Sales User Profile": "sales",
    "Nirmaan Estimations User Profile": "est_user", "Nirmaan Estimations Lead Profile": "est_lead",
    "CRM Sales User Profile": "sales", "CRM Estimations User Profile": "est_user",
    "CRM Estimations Lead Profile": "est_lead",
    "CRM Admin": "admin", "CRM Sales": "sales", "CRM Estimations User": "est_user", "CRM Estimations Lead": "est_lead",
}


def snapshot(site, table, role_field, out):
    import frappe
    frappe.init(site=site, sites_path=os.getcwd())
    frappe.connect()
    snap = {"site": site, "totals": {}, "users": {}}
    frappe.set_user("Administrator")
    for dt in DOCTYPES:
        snap["totals"][dt] = frappe.db.count(dt)
    people = frappe.get_all(table, fields=["name", role_field], filters=[["name", "not like", "qa.%"]])
    for p in people:
        email, prof = p["name"], p.get(role_field)
        if not frappe.db.get_value("User", email, "enabled"):
            continue
        frappe.set_user(email)
        row = {"role": ROLE_MAP.get(prof, prof), "counts": {}, "checksums": {}}
        for dt in DOCTYPES:
            try:
                names = sorted(frappe.get_list(dt, pluck="name", limit_page_length=0))
                row["counts"][dt] = len(names)
                row["checksums"][dt] = hashlib.sha1("\n".join(names).encode()).hexdigest()[:12]
            except frappe.PermissionError:
                row["counts"][dt] = "denied"
            except Exception as e:  # noqa: BLE001
                row["counts"][dt] = f"error:{type(e).__name__}"
            frappe.db.rollback()
        snap["users"][email] = row
        frappe.set_user("Administrator")
    with open(out, "w") as fh:
        json.dump(snap, fh, indent=1, sort_keys=True)
    print(f"{len(snap['users'])} users -> {out}")
    frappe.destroy()


def compare(a_path, b_path):
    a, b = json.load(open(a_path)), json.load(open(b_path))
    problems = 0
    print("## Totals")
    for dt in DOCTYPES:
        x, y = a["totals"].get(dt), b["totals"].get(dt)
        flag = "" if x == y else "  <-- differs"
        problems += bool(flag)
        print(f"  {dt:<24} {x!s:>7} -> {y!s:<7}{flag}")
    print("## Per user")
    for email in sorted(set(a["users"]) | set(b["users"])):
        ua, ub = a["users"].get(email), b["users"].get(email)
        if not ua or not ub:
            print(f"  {email}: {'missing after' if ua else 'new after'}")
            problems += 1
            continue
        diffs = []
        if ua["role"] != ub["role"]:
            diffs.append(f"role {ua['role']} -> {ub['role']}")
        for dt in DOCTYPES:
            ca, cb = ua["counts"].get(dt), ub["counts"].get(dt)
            if ca != cb:
                diffs.append(f"{dt} {ca} -> {cb}")
            elif ua["checksums"].get(dt) != ub["checksums"].get(dt):
                diffs.append(f"{dt} same count, different records")
        if diffs:
            problems += 1
            print(f"  {email} ({ua['role']}): " + "; ".join(diffs))
    print(f"\n{problems} difference(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site")
    ap.add_argument("--people-table", default="CRM Users")
    ap.add_argument("--role-field", default="nirmaan_role_name")
    ap.add_argument("--out")
    ap.add_argument("--compare", nargs=2)
    a = ap.parse_args()
    if a.compare:
        sys.exit(compare(*a.compare))
    snapshot(a.site, a.people_table, a.role_field, a.out)
