"""Deterministic QA dataset: a few records owned by each QA user.

Names are fixed (not random) so that observed values are identical between the
'before' and 'after' runs. Everything is created as the QA admin and removed by
`tools/seed_users.py --teardown` (or `reset()` here).
"""
import datetime as dt

TODAY = dt.date.today().isoformat()
PKG = "QA-Package"


def spec(env):
    e = env.email
    return {
        "companies": {
            "sales": {"company_name": "QA-Co-Sales", "company_city": "Delhi", "assigned_sales": e("sales")},
            "sales2": {"company_name": "QA-Co-Sales2", "company_city": "Pune", "assigned_sales": e("sales2")},
        },
        "contacts": {
            "sales": {"first_name": "QA-Contact", "last_name": "Sales", "email": "qa-contact-sales@nirmaan.test",
                      "mobile": "9000000001", "company": "QA-Co-Sales", "assigned_sales": e("sales")},
            "sales2": {"first_name": "QA-Contact", "last_name": "SalesTwo", "email": "qa-contact-sales2@nirmaan.test",
                       "mobile": "9000000002", "company": "QA-Co-Sales2", "assigned_sales": e("sales2")},
        },
        "boqs": {
            "sales": {"boq_name": "QA-BOQ-Sales", "company": "QA-Co-Sales", "contact": "qa-contact-sales@nirmaan.test",
                      "city": "Delhi", "boq_status": "New", "assigned_sales": e("sales"), "boq_submission_date": TODAY,
                      "boq_type": f'["{PKG}"]', "create_bcs": 1},
            "sales2": {"boq_name": "QA-BOQ-Sales2", "company": "QA-Co-Sales2", "contact": "qa-contact-sales2@nirmaan.test",
                       "city": "Pune", "boq_status": "New", "assigned_sales": e("sales2"), "boq_submission_date": TODAY},
        },
        "tasks": {
            "sales": {"title": "QA-Task-Sales", "type": "Call", "status": "Scheduled", "start_date": TODAY,
                      "company": "QA-Co-Sales", "contact": "qa-contact-sales@nirmaan.test", "boq": "QA-BOQ-Sales",
                      "assigned_sales": e("sales"), "task_profile": "Sales"},
            "sales2": {"title": "QA-Task-Sales2", "type": "Call", "status": "Scheduled", "start_date": TODAY,
                       "company": "QA-Co-Sales2", "contact": "qa-contact-sales2@nirmaan.test", "boq": "QA-BOQ-Sales2",
                       "assigned_sales": e("sales2"), "task_profile": "Sales"},
            "est_user": {"title": "QA-Task-EstUser", "type": "BOQ Review", "status": "Scheduled", "start_date": TODAY,
                         "company": "QA-Co-Sales", "boq": "QA-BOQ-Sales", "assigned_sales": e("est_user"),
                         "task_profile": "Estimates"},
            "est_lead": {"title": "QA-Task-EstLead", "type": "BOQ Review", "status": "Scheduled", "start_date": TODAY,
                         "company": "QA-Co-Sales2", "boq": "QA-BOQ-Sales2", "assigned_sales": e("est_lead"),
                         "task_profile": "Estimates"},
        },
    }


def reset(admin, env):
    """Delete QA records (children first) so a run starts from the same state."""
    p = env.prefix
    for dt_, field in [("CRM Task", "title"), ("CRM Project Estimation", "title"), ("CRM BOQ", "boq_name"),
                       ("CRM Contacts", "first_name"), ("CRM Company", "company_name")]:
        res = admin.get_list(dt_, fields=["name"], filters=[[field, "like", f"{p}%"]])
        for row in (res.data or []):
            admin.delete(dt_, row["name"])
    res = admin.get_list("CRM BOQ Package", fields=["name"], filters=[["package_name", "like", f"{p}%"]])
    for row in (res.data or []):
        admin.delete("CRM BOQ Package", row["name"])


def build(admin, env):
    """Create the dataset; returns {'companies': {...names}, 'tasks': {...}, ...} keyed by owner."""
    reset(admin, env)
    s = spec(env)
    admin.insert("CRM BOQ Package", {"package_name": PKG, "assigned_lead": env.email("est_lead")})
    out = {"package": PKG}
    for group, dt_ in [("companies", "CRM Company"), ("contacts", "CRM Contacts"), ("boqs", "CRM BOQ"),
                       ("tasks", "CRM Task")]:
        out[group] = {}
        for owner, doc in s[group].items():
            r = admin.insert(dt_, doc)
            if not r.ok:
                raise RuntimeError(f"QA data: cannot create {dt_} for {owner}: {r.status} {r.text[:300]}")
            out[group][owner] = r.data["name"]
    return out
