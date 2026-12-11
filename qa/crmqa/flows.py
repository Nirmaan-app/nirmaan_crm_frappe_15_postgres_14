"""Multi-step checks referenced from YAML as  check: flow / params: {name: <function>}.
Each returns a small dict of observations. Every flow cleans up the records it creates.
Record names start with the QA prefix so a crashed run is still cleaned by data.reset()."""
import time

TS = lambda: str(int(time.time() * 1000))[-7:]  # noqa: E731


def _people(ctx):
    return ctx.env.names["people_table"], ctx.env.names["people_role_field"]


# ----------------------------------------------------------------- API helpers
def people_visible(ctx, role, p):
    table, _ = _people(ctx)
    r = ctx.client(role).get_list(table, fields=["name"], filters=[["name", "=", ctx.env.email("admin")]])
    return r.outcome() if not r.ok else {"qa_admin": bool(r.data)}


def can_list(ctx, role, p):
    return ctx.client(role).get_list(p["doctype"], fields=["name"], limit=1).outcome()


def user_type(ctx, role, p):
    r = ctx.client("admin").get_doc("User", ctx.env.email(role))
    return r.data.get("user_type") if r.ok else r.outcome()


def edit_people_role(ctx, role, p):
    table, field = _people(ctx)
    target = ctx.env.email(role if p["target"] == "self" else p["target"])
    admin = ctx.client("admin")
    old = (admin.get_doc(table, target).data or {}).get(field)
    r = ctx.client(role).update(table, target, {field: ctx.env.profile("admin")})
    if r.ok:
        admin.update(table, target, {field: old})
    return r.outcome()


def create_user_via_api(ctx, role, p):
    email = f"qa.tmp-{role.replace('_', '')}@nirmaan.test"
    admin = ctx.client("admin")
    table, field = _people(ctx)
    _delete_user(admin, email, table)
    r = ctx.client(role).call(ctx.env.api("create_user"), email=email, first_name="QA", last_name="Temp",
                              role_profile_name=ctx.env.profile("sales"), mobile_no="9000000099")
    out = {"outcome": r.outcome()}
    if r.ok:
        row = admin.get_doc(table, email)
        out["people_row"] = row.ok
        out["people_role"] = ctx.unfmt((row.data or {}).get(field))
    _delete_user(admin, email, table)
    return out


def _delete_user(admin, email, table):
    for dt in (table, "User"):
        if admin.get_doc(dt, email).ok:
            admin.delete(dt, email)


# ------------------------------------------------------------ integration flows
def boq_estimations(ctx, role, p):
    """A fresh project with QA-Package and create_bcs=1: which rows are auto-created, for whom."""
    admin, boq = ctx.client("admin"), "QA-BOQ-Route"
    admin.delete("CRM BOQ", boq)
    admin.insert("CRM BOQ", {"boq_name": boq, "company": ctx.data["companies"]["sales"], "city": "Delhi",
                             "boq_submission_date": "2030-06-30", "boq_type": f'["{ctx.data["package"]}"]',
                             "create_bcs": 1})
    rows = admin.get_list("CRM Project Estimation", fields=["document_type", "status", "assigned_to", "deadline"],
                          filters=[["parent_project", "=", boq]]).data or []
    admin.delete("CRM BOQ", boq)
    return {"count": len(rows), "types": sorted(r["document_type"] for r in rows),
            "assigned_to": sorted({ctx.unfmt(r["assigned_to"]) for r in rows}),
            "statuses": sorted({r["status"] for r in rows}),
            "deadline_is_submission_date": all(r["deadline"] == "2030-06-30" for r in rows)}


def _mk_pkg2(admin, ctx):
    name = "QA-Package-2"
    if not admin.get_doc("CRM BOQ Package", name).ok:
        admin.insert("CRM BOQ Package", {"package_name": name, "assigned_lead": ctx.env.email("est_lead")})
    return name


def _est(admin, boq, pkg, kind="BOQ"):
    return f"{boq} - {pkg} {kind}"


def status_derivation(ctx, role, p):
    """BOQ status/value follow the BOQ-type estimation rows until a locking status is set."""
    admin = ctx.client("admin")
    pkg1, pkg2 = ctx.data["package"], _mk_pkg2(admin, ctx)
    boq = "QA-BOQ-Derive"
    admin.delete("CRM BOQ", boq)
    admin.insert("CRM BOQ", {"boq_name": boq, "company": ctx.data["companies"]["sales"], "city": "Delhi",
                             "boq_status": "New", "assigned_sales": ctx.env.email("sales"),
                             "boq_submission_date": "2030-01-31", "boq_type": f'["{pkg1}", "{pkg2}"]'})
    st = lambda: admin.get_doc("CRM BOQ", boq).data  # noqa: E731
    out = {"initial": st()["boq_status"]}
    e1, e2 = _est(admin, boq, pkg1), _est(admin, boq, pkg2)
    admin.update("CRM Project Estimation", e1, {"status": "In-Progress", "sub_status": "WIP"})
    out["one_in_progress"] = st()["boq_status"]
    admin.update("CRM Project Estimation", e1, {"status": "BOQ Submitted", "value": 100})
    d = st()
    out["one_submitted"], out["value_after_one"] = d["boq_status"], d["boq_value"]
    admin.update("CRM Project Estimation", e2, {"status": "BOQ Submitted", "value": 200})
    d = st()
    out["both_submitted"], out["value_after_both"] = d["boq_status"], d["boq_value"]
    admin.update("CRM BOQ", boq, {"boq_status": "Won", "deal_status": "Hot"})
    d = st()
    out["won_deal_status"] = d["deal_status"]
    admin.update("CRM Project Estimation", e1, {"status": "Revision Pending", "sub_status": "WIP"})
    out["won_is_locked"] = st()["boq_status"]
    admin.delete("CRM BOQ", boq)
    left = admin.get_list("CRM Project Estimation", fields=["name"], filters=[["parent_project", "=", boq]]).data
    out["children_deleted_with_boq"] = not left
    return out


def estimation_value_rule(ctx, role, p):
    """Submitting a BOQ row (or finishing a BCS row) needs a value > 0. Runs as `role`."""
    admin, c = ctx.client("admin"), ctx.client(role)
    boq = ctx.data["boqs"]["sales"]
    e_boq, e_bcs = _est(admin, boq, ctx.data["package"]), _est(admin, boq, ctx.data["package"], "BCS")
    out = {
        "boq_submitted_value_0": c.update("CRM Project Estimation", e_boq, {"status": "BOQ Submitted", "value": 0}).outcome(),
        "bcs_done_value_0": c.update("CRM Project Estimation", e_bcs, {"status": "Done", "value": 0}).outcome(),
        "boq_submitted_value_50": c.update("CRM Project Estimation", e_boq, {"status": "BOQ Submitted", "value": 50}).outcome(),
    }
    out["parent_value"] = admin.get_doc("CRM BOQ", boq).data["boq_value"]
    for e in (e_boq, e_bcs):
        admin.update("CRM Project Estimation", e, {"status": "New", "value": 0})
    admin.update("CRM BOQ", boq, {"boq_status": "New"})
    return out


def company_reassign_cascade(ctx, role, p):
    admin = ctx.client("admin")
    co, s1, s2 = "QA-Co-Cascade", ctx.env.email("sales"), ctx.env.email("sales2")
    _cleanup_company(admin, co)
    admin.insert("CRM Company", {"company_name": co, "company_city": "Delhi", "assigned_sales": s1})
    admin.insert("CRM Contacts", {"first_name": "QA-Cascade", "email": "qa-cascade@nirmaan.test", "company": co,
                                  "mobile": "9000000003", "assigned_sales": s1})
    admin.insert("CRM BOQ", {"boq_name": "QA-BOQ-Cascade", "company": co, "city": "Delhi", "assigned_sales": s1})
    t = admin.insert("CRM Task", {"title": "QA-Task-Cascade", "type": "Call", "company": co, "start_date": "2030-01-01",
                                  "assigned_sales": s1, "task_profile": "Sales"}).data["name"]
    other = admin.insert("CRM Task", {"title": "QA-Task-Cascade-Other", "type": "Call", "company": co,
                                      "start_date": "2030-01-01", "assigned_sales": ctx.env.email("est_user"),
                                      "task_profile": "Estimates"}).data["name"]
    admin.update("CRM Company", co, {"assigned_sales": s2})
    g = lambda dt, n: ctx.unfmt(admin.get_doc(dt, n).data["assigned_sales"])  # noqa: E731
    out = {"contact": g("CRM Contacts", "qa-cascade@nirmaan.test"), "boq": g("CRM BOQ", "QA-BOQ-Cascade"),
           "task": g("CRM Task", t), "task_of_someone_else": g("CRM Task", other)}
    _cleanup_company(admin, co)
    return out


def _cleanup_company(admin, co):
    for dt, f in [("CRM Task", "company"), ("CRM BOQ", "company"), ("CRM Contacts", "company")]:
        for r in admin.get_list(dt, fields=["name"], filters=[[f, "=", co]]).data or []:
            admin.delete(dt, r["name"])
    admin.delete("CRM Company", co)


def meeting_updates_last_meeting(ctx, role, p):
    """Completing an In Person Meeting stamps last_meeting on its company and contact."""
    admin = ctx.client("admin")
    co, ct = ctx.data["companies"]["sales"], ctx.data["contacts"]["sales"]
    day = "2026-01-15"
    created_done = admin.insert("CRM Task", {"title": "QA-Task-Meet-Done", "type": "In Person Meeting", "status": "Completed",
                                             "start_date": "2026-01-10", "company": co, "contact": ct,
                                             "assigned_sales": ctx.env.email("sales"), "task_profile": "Sales"}).data["name"]
    out = {"insert_completed_sets_date": admin.get_doc("CRM Company", co).data.get("last_meeting") == "2026-01-10"}
    t = admin.insert("CRM Task", {"title": "QA-Task-Meet", "type": "In Person Meeting", "status": "Scheduled",
                                  "start_date": day, "company": co, "contact": ct,
                                  "assigned_sales": ctx.env.email("sales"), "task_profile": "Sales"}).data["name"]
    ctx.client("sales").update("CRM Task", t, {"status": "Completed", "remarks": "QA met"})
    out["company_last_meeting"] = admin.get_doc("CRM Company", co).data.get("last_meeting") == day
    out["contact_last_meeting"] = admin.get_doc("CRM Contacts", ct).data.get("last_meeting") == day
    c2 = admin.insert("CRM Task", {"title": "QA-Task-Call", "type": "Call", "status": "Scheduled", "start_date": "2026-02-01",
                                   "company": co, "contact": ct, "assigned_sales": ctx.env.email("sales"),
                                   "task_profile": "Sales"}).data["name"]
    admin.update("CRM Task", c2, {"status": "Completed"})
    out["call_does_not_change_it"] = admin.get_doc("CRM Company", co).data.get("last_meeting") == day
    for n in (t, c2, created_done):
        admin.delete("CRM Task", n)
    admin.update("CRM Company", co, {"last_meeting": None})
    admin.update("CRM Contacts", ct, {"last_meeting": None})
    return out


def owner_stamping(ctx, role, p):
    """Create records as `role` while naming sales2 as owner; see who ends up assigned."""
    c, admin, s2 = ctx.client(role), ctx.client("admin"), ctx.env.email("sales2")
    tag = role.replace("_", "")
    out = {}
    co = f"QA-Co-Own-{tag}"
    r = c.insert("CRM Company", {"company_name": co, "company_city": "Delhi", "assigned_sales": s2})
    out["company"] = ctx.unfmt(r.data["assigned_sales"]) if r.ok else r.outcome()
    em = f"qa-own-{tag}@nirmaan.test"
    r = c.insert("CRM Contacts", {"first_name": "QA-Own", "email": em, "mobile": "9000000004",
                                  "company": ctx.data["companies"]["sales"], "assigned_sales": s2})
    out["contact"] = ctx.unfmt(r.data["assigned_sales"]) if r.ok else r.outcome()
    r = c.insert("CRM BOQ", {"boq_name": f"QA-BOQ-Own-{tag}", "company": ctx.data["companies"]["sales"],
                             "city": "Delhi", "assigned_sales": s2, "assigned_estimations": s2})
    out["boq"] = ctx.unfmt(r.data["assigned_sales"]) if r.ok else r.outcome()
    out["boq_estimations_field"] = (ctx.unfmt(r.data.get("assigned_estimations")) or "") if r.ok else r.outcome()
    r = c.insert("CRM Task", {"title": f"QA-Task-Own-{tag}", "type": "Call", "start_date": "2030-01-01",
                              "company": ctx.data["companies"]["sales"], "assigned_sales": s2, "task_profile": "Sales"})
    out["task"] = ctx.unfmt(r.data["assigned_sales"]) if r.ok else r.outcome()
    if r.ok:
        admin.delete("CRM Task", r.data["name"])
    admin.delete("CRM BOQ", f"QA-BOQ-Own-{tag}")
    admin.delete("CRM Contacts", em)
    admin.delete("CRM Company", co)
    return out


def boq_validation(ctx, role, p):
    c = ctx.client(role)
    co = ctx.data["companies"]["sales"]
    out = {"no_city": c.insert("CRM BOQ", {"boq_name": "QA-BOQ-NoCity", "company": co}).outcome(),
           "bad_stack_link": c.insert("CRM BOQ", {"boq_name": "QA-BOQ-BadLink", "company": co, "city": "Delhi",
                                                  "stack_project_link": "not a link"}).outcome()}
    r = c.insert("CRM BOQ", {"boq_name": "QA-BOQ-GoodLink", "company": co, "city": "Delhi",
                             "stack_project_link": "https://stack.example.com/projects/PR-1"})
    out["good_stack_link"] = r.outcome()
    for n in ("QA-BOQ-NoCity", "QA-BOQ-BadLink", "QA-BOQ-GoodLink"):
        ctx.client("admin").delete("CRM BOQ", n)
    return out


def boq_package_edit(ctx, role, p):
    """Removing a package deletes its rows; turning BCS off deletes BCS rows; deadline cascades only on request."""
    admin = ctx.client("admin")
    pkg1, pkg2 = ctx.data["package"], _mk_pkg2(admin, ctx)
    boq = "QA-BOQ-Pkg"
    admin.delete("CRM BOQ", boq)
    admin.insert("CRM BOQ", {"boq_name": boq, "company": ctx.data["companies"]["sales"], "city": "Delhi",
                             "boq_submission_date": "2030-01-31", "boq_type": f'["{pkg1}", "{pkg2}"]', "create_bcs": 1})
    rows = lambda: admin.get_list("CRM Project Estimation", fields=["name", "document_type", "package_name", "deadline"],  # noqa: E731
                                  filters=[["parent_project", "=", boq]]).data or []
    out = {"rows_initial": len(rows())}
    admin.update("CRM BOQ", boq, {"boq_type": f'["{pkg1}"]'})
    out["rows_after_removing_pkg2"] = len(rows())
    admin.update("CRM BOQ", boq, {"create_bcs": 0})
    out["bcs_rows_after_bcs_off"] = sum(1 for r in rows() if r["document_type"] == "BCS")
    admin.update("CRM BOQ", boq, {"boq_submission_date": "2030-02-28"})
    out["deadline_without_cascade"] = rows()[0]["deadline"]
    admin.update("CRM BOQ", boq, {"boq_submission_date": "2030-03-31", "cascade_deadline": 1})
    out["deadline_with_cascade"] = rows()[0]["deadline"]
    admin.delete("CRM BOQ", boq)
    return out


def member_profile_sync(ctx, role, p):
    """Admin changes a member's designation: the people row's role follows; restored after."""
    admin = ctx.client("admin")
    table, field = _people(ctx)
    u = ctx.env.email("sales2")
    args = dict(user_id=u, first_name="QA", last_name="SalesTwo", mobile_no="")
    admin.call(ctx.env.api("update_member"), role_profile_name=ctx.env.profile("est_user"), **args)
    out = {"people_role": ctx.unfmt(admin.get_doc(table, u).data.get(field))}
    out["login_profile"] = ctx.unfmt(admin.get_doc("User", u).data.get("role_profile_name"))
    admin.call(ctx.env.api("update_member"), role_profile_name=ctx.env.profile("sales"), **args)
    out["restored"] = ctx.unfmt(admin.get_doc(table, u).data.get(field))
    return out


def package_lead_not_retroactive(ctx, role, p):
    admin = ctx.client("admin")
    pkg = ctx.data["package"]
    e_old = _est(admin, ctx.data["boqs"]["sales"], pkg)
    admin.update("CRM BOQ Package", pkg, {"assigned_lead": ctx.env.email("admin")})
    admin.delete("CRM BOQ", "QA-BOQ-NewLead")
    admin.insert("CRM BOQ", {"boq_name": "QA-BOQ-NewLead", "company": ctx.data["companies"]["sales"], "city": "Delhi",
                             "boq_type": f'["{pkg}"]'})
    out = {"existing_row": ctx.unfmt(admin.get_doc("CRM Project Estimation", e_old).data["assigned_to"]),
           "new_row": ctx.unfmt(admin.get_doc("CRM Project Estimation", _est(admin, "QA-BOQ-NewLead", pkg)).data["assigned_to"])}
    admin.delete("CRM BOQ", "QA-BOQ-NewLead")
    admin.update("CRM BOQ Package", pkg, {"assigned_lead": ctx.env.email("est_lead")})
    return out


def remark_note(ctx, role, p):
    c, boq = ctx.client(role), ctx.data["boqs"]["sales"]
    r = c.insert("CRM Note", {"reference_doctype": "CRM BOQ", "reference_docname": boq, "title": "QA-Remark",
                              "content": "QA remark body"})
    out = {"create": r.outcome()}
    if r.ok:
        listed = c.get_list("CRM Note", fields=["name"], filters=[["reference_docname", "=", boq],
                                                                  ["title", "=", "QA-Remark"]]).data or []
        out["listed_on_project"] = len(listed) == 1
        ctx.client("admin").delete("CRM Note", r.data["name"])
    return out


def rename_company(ctx, role, p):
    """Renaming a company ID (the CRM's rename feature) updates every link to it."""
    admin = ctx.client("admin")
    old, new = "QA-Co-Rename", "QA-Co-Renamed"
    for n in (old, new):
        _cleanup_company(admin, n)
    admin.insert("CRM Company", {"company_name": old, "company_city": "Delhi"})
    admin.insert("CRM BOQ", {"boq_name": "QA-BOQ-Rename", "company": old, "city": "Delhi"})
    t = admin.insert("CRM Task", {"title": "QA-Task-Rename", "type": "Call", "company": old, "start_date": "2030-01-01"}).data["name"]
    r = ctx.client(role).call("frappe.model.rename_doc.update_document_title", doctype="CRM Company", docname=old,
                              name=new, merge=0)
    out = {"rename": r.outcome()}
    if r.ok:
        out["boq_points_to_new"] = admin.get_doc("CRM BOQ", "QA-BOQ-Rename").data["company"] == new
        out["task_points_to_new"] = admin.get_doc("CRM Task", t).data["company"] == new
        out["old_gone"] = admin.get_doc("CRM Company", old).outcome() == "not_found"
    admin.delete("CRM Task", t)
    admin.delete("CRM BOQ", "QA-BOQ-Rename")
    for n in (old, new):
        admin.delete("CRM Company", n)
    return out


def unknown_contact(ctx, role, p):
    r = ctx.client(role).get_doc("CRM Contacts", "unknown@nirmaan.app")
    return {"exists": r.ok, "first_name": (r.data or {}).get("first_name")}


def duplicate_names(ctx, role, p):
    """The server enforces unique IDs for company / project / contact."""
    c = ctx.client(role)
    return {"company": c.insert("CRM Company", {"company_name": ctx.data["companies"]["sales"], "company_city": "Delhi"}).outcome(),
            "boq": c.insert("CRM BOQ", {"boq_name": ctx.data["boqs"]["sales"], "city": "Delhi"}).outcome(),
            "contact": c.insert("CRM Contacts", {"first_name": "QA-Dup", "email": ctx.data["contacts"]["sales"]}).outcome()}


def norole_lists(ctx, role, p):
    c = ctx.client(role)
    return {k: c.get_list(dt, fields=["name"], limit=1).outcome()
            for k, dt in (("task", "CRM Task"), ("boq", "CRM BOQ"), ("company", "CRM Company"))}


# ------------------------------------------------------- state machine matrices
NEEDS_VALUE = {"BOQ Submitted", "Partial BOQ Submitted", "Revision Submitted", "Done"}


def _matrix_project(ctx, admin, name, packages=2, create_bcs=0):
    pkgs = [ctx.data["package"], _mk_pkg2(admin, ctx)][:packages]
    admin.delete("CRM BOQ", name)
    r = admin.insert("CRM BOQ", {"boq_name": name, "company": ctx.data["companies"]["sales"], "city": "Delhi",
                                 "boq_submission_date": "2030-01-31", "create_bcs": create_bcs,
                                 "boq_type": json_list(pkgs)})
    assert r.ok, r.text
    return [_est(admin, name, p) for p in pkgs], [_est(admin, name, p, "BCS") for p in pkgs]


def json_list(xs):
    import json
    return json.dumps(xs)


def _set_row(admin, row, status, value=None):
    v = value if value is not None else (10 if status in NEEDS_VALUE else 0)
    return admin.update("CRM Project Estimation", row, {"status": status, "value": v,
                                                        "sub_status": "WIP" if status in ("In-Progress", "Revision Pending") else None})


def derive_matrix(ctx, role, p):
    """For each combo [row1, row2?]: reset rows to New and project to New, set row1 then row2,
    observe the project status. Order of setting matters because 'no rule matched' keeps the old status."""
    admin, name = ctx.client("admin"), "QA-BOQ-Matrix"
    rows, _ = _matrix_project(ctx, admin, name, packages=max(len(c) for c in p["combos"]))
    out = {}
    for combo in p["combos"]:
        for r in rows:
            _set_row(admin, r, "New")
        admin.update("CRM BOQ", name, {"boq_status": "New"})
        for r, st in zip(rows, combo):
            _set_row(admin, r, st)
        out[" + ".join(combo)] = admin.get_doc("CRM BOQ", name).data["boq_status"]
    admin.delete("CRM BOQ", name)
    return out


def lock_matrix(ctx, role, p):
    """A project in a locking status keeps it when estimation rows change; its value still updates."""
    admin, name = ctx.client("admin"), "QA-BOQ-Lock"
    rows, _ = _matrix_project(ctx, admin, name, packages=1)
    out = {}
    for st in p["statuses"]:
        _set_row(admin, rows[0], "New")
        admin.update("CRM BOQ", name, {"boq_status": st, "remarks": "QA lock test", "deal_status": None})
        _set_row(admin, rows[0], "BOQ Submitted", value=40)
        d = admin.get_doc("CRM BOQ", name).data
        out[st] = {"status": d["boq_status"], "value": d["boq_value"], "deal_status": d.get("deal_status")}
    # leaving a lock: set status back to New by hand, then the next row change re-derives
    admin.update("CRM BOQ", name, {"boq_status": "New"})
    _set_row(admin, rows[0], "Revision Submitted", value=45)
    out["unlocked_then_row_changed"] = admin.get_doc("CRM BOQ", name).data["boq_status"]
    admin.delete("CRM BOQ", name)
    return out


def value_rules(ctx, role, p):
    admin, name = ctx.client("admin"), "QA-BOQ-Value"
    rows, bcs = _matrix_project(ctx, admin, name, packages=2, create_bcs=1)
    _set_row(admin, rows[0], "BOQ Submitted", value=12.5)
    _set_row(admin, rows[1], "In-Progress", value=100)
    _set_row(admin, bcs[0], "Done", value=999)
    out = {"boq_rows_only_decimal": admin.get_doc("CRM BOQ", name).data["boq_value"]}
    _set_row(admin, rows[0], "BOQ Submitted", value=20)
    out["integer_sum"] = admin.get_doc("CRM BOQ", name).data["boq_value"]
    admin.delete("CRM BOQ", name)
    admin.delete("CRM BOQ", "QA-BOQ-Legacy")
    admin.insert("CRM BOQ", {"boq_name": "QA-BOQ-Legacy", "company": ctx.data["companies"]["sales"], "city": "Delhi",
                             "boq_value": "55"})
    admin.update("CRM BOQ", "QA-BOQ-Legacy", {"remarks": "touch"})
    out["no_rows_keeps_typed_value"] = admin.get_doc("CRM BOQ", "QA-BOQ-Legacy").data["boq_value"]
    admin.delete("CRM BOQ", "QA-BOQ-Legacy")
    return out


def estimation_value_matrix(ctx, role, p):
    """Every status x document type, saved with value 0: which ones the server refuses."""
    admin, name = ctx.client("admin"), "QA-BOQ-EstVal"
    rows, bcs = _matrix_project(ctx, admin, name, packages=1, create_bcs=1)
    c = ctx.client(role)
    out = {}
    for kind, row, statuses in (("BOQ", rows[0], p["boq_statuses"]), ("BCS", bcs[0], p["bcs_statuses"])):
        for st in statuses:
            admin.update("CRM Project Estimation", row, {"status": "New", "value": 0})
            out[f"{kind}:{st}"] = c.update("CRM Project Estimation", row, {"status": st, "value": 0}).outcome()
    admin.delete("CRM BOQ", name)
    return out


def server_free_text_status(ctx, role, p):
    """Status fields are free text on the server: the UI is the only gate."""
    admin, c = ctx.client("admin"), ctx.client(role)
    out = {}
    r = c.insert("CRM BOQ", {"boq_name": "QA-BOQ-OddStatus", "company": ctx.data["companies"]["sales"], "city": "Delhi",
                             "boq_status": "Banana", "deal_status": "Lukewarm"})
    out["project_status_any_text"] = r.outcome()
    admin.delete("CRM BOQ", "QA-BOQ-OddStatus")
    r = c.insert("CRM Task", {"title": "QA-Task-OddStatus", "type": "Telepathy", "status": "Maybe", "start_date": "2030-01-01",
                              "company": ctx.data["companies"]["sales"], "task_profile": "Sales"})
    out["task_status_any_text"] = r.outcome()
    if r.ok:
        admin.delete("CRM Task", r.data["name"])
    row = _est(admin, ctx.data["boqs"]["sales"], ctx.data["package"])
    out["estimation_doc_type_enforced"] = c.update("CRM Project Estimation", row, {"document_type": "XYZ"}).outcome()
    out["estimation_status_any_text"] = c.update("CRM Project Estimation", row, {"status": "Sleeping"}).outcome()
    admin.update("CRM Project Estimation", row, {"status": "New", "document_type": "BOQ"})
    admin.update("CRM BOQ", ctx.data["boqs"]["sales"], {"boq_status": "New"})
    return out


def task_transitions_server(ctx, role, p):
    """Server accepts any task status move (Completed -> Scheduled etc.); records what happens."""
    admin, c = ctx.client("admin"), ctx.client(role)
    t = admin.insert("CRM Task", {"title": "QA-Task-Trans", "type": "Call", "status": "Scheduled", "start_date": "2030-01-01",
                                  "company": ctx.data["companies"]["sales"], "assigned_sales": ctx.env.email(role),
                                  "task_profile": "Sales"}).data["name"]
    out = {}
    for a, b in p["moves"]:
        admin.update("CRM Task", t, {"status": a})
        out[f"{a}->{b}"] = c.update("CRM Task", t, {"status": b}).outcome()
    admin.delete("CRM Task", t)
    return out


def estimation_deadlines(ctx, role, p):
    admin = ctx.client("admin")
    rows = admin.get_list("CRM Project Estimation", fields=["deadline"],
                          filters=[["parent_project", "=", ctx.data["boqs"]["sales"]]]).data or []
    return {"row_deadlines": sorted({r["deadline"] or "" for r in rows})}
