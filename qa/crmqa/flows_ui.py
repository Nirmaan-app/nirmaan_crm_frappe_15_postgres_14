"""End-to-end feature flows driven through the browser, verified through the API.
Each flow: open the screen as `role`, do what a user does, then read the saved record
back as admin and report what was stored. All created records start with 'QA-' and are removed."""
import datetime as dt
import re
from urllib.parse import quote

from . import ui

IN_A_WEEK = (dt.date.today() + dt.timedelta(days=7)).isoformat()
TODAY = dt.date.today().isoformat()


def _tag(role):
    return role.replace("_", "")


def ui_create_company(ctx, role, p):
    name = f"QA-UI-Co-{_tag(role)}"
    admin = ctx.client("admin")
    admin.delete("CRM Company", name)
    page = ctx.page(role)
    ui.goto(ctx, page, "/")
    d = ui.open_fab(page, "Add New Company")
    ui.fill(d, "Company Name", name)
    ui.choose(d, "City", "Delhi")
    ui.choose(d, "Company Type", p.get("company_type", "End Client"))
    ui.click(d, "Confirm")
    out = {"toast": bool(ui.toast(page, f'Company "{name}" created')), "dialog_closed": ui.dialog_closed(page)}
    r = admin.get_doc("CRM Company", name)
    out["saved"] = r.ok
    if r.ok:
        out["city"] = r.data.get("company_city")
        out["assigned_sales"] = ctx.unfmt(r.data.get("assigned_sales")) or ""
        out["priority"] = r.data.get("priority")
    admin.delete("CRM Company", name)
    return out


def ui_create_contact(ctx, role, p):
    email = f"qa-ui-{_tag(role)}@nirmaan.test"
    admin = ctx.client("admin")
    admin.delete("CRM Contacts", email)
    page = ctx.page(role)
    ui.goto(ctx, page, "/")
    d = ui.open_fab(page, "Add New Contact")
    ui.fill(d, "Name", "QA-UI-Contact")
    ui.fill(d, "Mobile", "9000000011")
    ui.fill(d, "Email", email)
    ui.choose(d, "Company", ctx.data["companies"]["sales"])
    ui.click(d, "Confirm")
    out = {"toast": bool(ui.toast(page, "Contact .* created")), "dialog_closed": ui.dialog_closed(page)}
    r = admin.get_doc("CRM Contacts", email)
    out["saved"] = r.ok
    if r.ok:
        out["company"] = r.data.get("company")
        out["assigned_sales"] = ctx.unfmt(r.data.get("assigned_sales")) or ""
    admin.delete("CRM Contacts", email)
    return out


def ui_create_project(ctx, role, p):
    name = f"QA-UI-BOQ-{_tag(role)}"
    admin = ctx.client("admin")
    admin.delete("CRM BOQ", name)
    page = ctx.page(role)
    ui.goto(ctx, page, "/")
    d = ui.open_fab(page, "Add New Project")
    ui.fill(d, "Project Name", name)
    ui.choose(d, "Company", ctx.data["companies"]["sales"])
    ui.choose(d, "Packages", ctx.data["package"])
    d.get_by_role("heading").first.click()  # close the multi-select menu
    ui.fill(d, "Project Submission Deadline", IN_A_WEEK)
    ui.choose(d, "City", "Delhi")
    ui.click(d, "Confirm")
    out = {"toast": bool(ui.toast(page, f'BOQ "{name}" created')), "dialog_closed": ui.dialog_closed(page)}
    r = admin.get_doc("CRM BOQ", name)
    out["saved"] = r.ok
    if r.ok:
        out["status"] = r.data.get("boq_status")
        out["assigned_sales"] = ctx.unfmt(r.data.get("assigned_sales")) or ""
        rows = admin.get_list("CRM Project Estimation", fields=["document_type", "assigned_to"],
                              filters=[["parent_project", "=", name]]).data or []
        out["estimation_rows"] = sorted(f"{x['document_type']}:{ctx.unfmt(x['assigned_to'])}" for x in rows)
    admin.delete("CRM BOQ", name)
    return out


def ui_create_sales_task(ctx, role, p):
    admin = ctx.client("admin")
    remark = f"QA-UI-Task-{_tag(role)}"
    page = ctx.page(role)
    ui.goto(ctx, page, "/tasks")
    d = ui.open_fab(page, "Add New Task")
    if role == "admin":
        d.get_by_role("button", name="Sales Task").click()
        page.wait_for_timeout(800)
        d = ui.dialog(page)
        ui.choose(d, "Sales Person:", "QA Sales", typed="QA Sales")
    ui.choose(d, "Task Type", "Call")
    ui.fill(d, "Date", TODAY)
    ui.choose(d, "Company", ctx.data["companies"]["sales"])
    ui.choose(d, "Contact", "QA-Contact", typed="QA-Contact")
    ui.fill(d, "Remarks", remark)
    ui.click(d, "Confirm")
    out = {"toast": bool(ui.toast(page, "Task created")), "dialog_closed": ui.dialog_closed(page)}
    rows = admin.get_list("CRM Task", fields=["name", "status", "type", "assigned_sales", "task_profile", "company"],
                          filters=[["remarks", "=", remark]]).data or []
    out["saved"] = len(rows) == 1
    if rows:
        t = rows[0]
        out.update(status=t["status"], type=t["type"], task_profile=t["task_profile"],
                   assigned_sales=ctx.unfmt(t["assigned_sales"]), company=t["company"])
        for t in rows:
            admin.delete("CRM Task", t["name"])
    return out


def ui_update_task_status(ctx, role, p):
    """Open a scheduled task, Update Status -> Completed with a remark."""
    admin = ctx.client("admin")
    t = admin.insert("CRM Task", {"title": "QA-Task-UIStatus", "type": "Call", "status": "Scheduled", "start_date": TODAY,
                                  "company": ctx.data["companies"]["sales"], "contact": ctx.data["contacts"]["sales"],
                                  "assigned_sales": ctx.env.email(role), "task_profile": "Sales"}).data["name"]
    page = ctx.page(role)
    ui.goto(ctx, page, f"/tasks/task?id={t}")
    page.get_by_role("button", name="Update Status").first.click()
    d = ui.dialog(page)
    ui.choose(d, "Update Status To", "Completed")
    ui.fill(d, "Remarks", "QA done via UI")
    ui.click(d, "Confirm")
    out = {"toast": bool(ui.toast(page, "Task status updated")), "dialog_closed": ui.dialog_closed(page)}
    doc = admin.get_doc("CRM Task", t).data
    out.update(status=doc["status"], remarks=doc["remarks"])
    admin.delete("CRM Task", t)
    return out


def ui_deal_status(ctx, role, p):
    admin, boq = ctx.client("admin"), ctx.data["boqs"]["sales"]
    page = ctx.page(role)
    ui.goto(ctx, page, f"/boqs/boq?id={boq}")
    page.get_by_role("button", name="Update", exact=True).first.click()
    d = ui.dialog(page)
    ui.choose(d, "Deal Status", "Hot")
    ui.click(d, "Update Status")
    out = {"toast": bool(ui.toast(page, "Statuses for BOQ")), "dialog_closed": ui.dialog_closed(page)}
    out["deal_status"] = admin.get_doc("CRM BOQ", boq).data.get("deal_status")
    admin.update("CRM BOQ", boq, {"deal_status": None})
    return out


def ui_add_remark(ctx, role, p):
    admin, boq = ctx.client("admin"), ctx.data["boqs"]["sales"]
    title = f"QA-UI-Remark-{_tag(role)}"
    page = ctx.page(role)
    ui.goto(ctx, page, f"/boqs/boq?id={boq}")
    page.get_by_role("button", name="Add Remarks").first.click()
    d = ui.dialog(page)
    ui.fill(d, "Title", title)
    ui.fill(d, "Remark Content", "QA remark from UI")
    ui.click(d, "Add Remark")
    out = {"toast": bool(ui.toast(page, "Remark added successfully")), "dialog_closed": ui.dialog_closed(page)}
    notes = admin.get_list("CRM Note", fields=["name"], filters=[["title", "=", title]]).data or []
    out["saved"] = len(notes) == 1
    page.wait_for_timeout(1500)
    out["shown_on_page_without_reload"] = page.get_by_text(title).count() > 0
    for n in notes:
        admin.delete("CRM Note", n["name"])
    return out


def ui_edit_estimation(ctx, role, p):
    """Estimations set a BOQ row to 'BOQ Submitted' with a value through the pencil on the project page."""
    admin, boq = ctx.client("admin"), ctx.data["boqs"]["sales"]
    row = f"{boq} - {ctx.data['package']} BOQ"
    page = ctx.page(role)
    ui.goto(ctx, page, f"/boqs/boq?id={boq}")
    tr = page.locator("tr").filter(has_text=f"{ctx.data['package']} BOQ").first
    tr.locator("button").last.click()
    d = ui.dialog(page)
    ui.choose(d, "Status", "BOQ Submitted")
    ui.fill(d, "BOQ Value", "75")
    ui.click(d, "Save Changes")
    out = {"toast": bool(ui.toast(page, "Estimation updated successfully")), "dialog_closed": ui.dialog_closed(page)}
    e = admin.get_doc("CRM Project Estimation", row).data
    b = admin.get_doc("CRM BOQ", boq).data
    out.update(row_status=e["status"], row_value=float(e["value"] or 0), project_status=b["boq_status"],
               project_value=b["boq_value"])
    admin.update("CRM Project Estimation", row, {"status": "New", "value": 0})
    admin.update("CRM BOQ", boq, {"boq_status": "New"})
    return out


def ui_add_package(ctx, role, p):
    admin, name = ctx.client("admin"), "QA-UI-Package"
    admin.delete("CRM BOQ Package", name)
    page = ctx.page(role)
    ui.goto(ctx, page, "/team/packages")
    page.get_by_role("button", name="Add Package").first.click()
    d = ui.dialog(page)
    ui.fill(d, "Package Name", name)
    ui.choose(d, "Assigned Estimation Lead", "QA EstLead", typed="QA")
    ui.click(d, "Save")
    page.wait_for_timeout(1500)
    r = admin.get_doc("CRM BOQ Package", name)
    out = {"saved": r.ok, "lead": ctx.unfmt((r.data or {}).get("assigned_lead")),
           "listed": page.get_by_text(name, exact=True).count() > 0}
    admin.delete("CRM BOQ Package", name)
    return out


def ui_global_search(ctx, role, p):
    page = ctx.page(role)
    ui.goto(ctx, page, "/?homeTab=sales_review")
    box = page.get_by_placeholder("Search Something...")
    box.click()
    box.fill(p.get("term", "QA-Co-Sales"))
    page.wait_for_timeout(2500)
    out = {}
    for t in p["expect_texts"]:
        out[t] = page.get_by_text(ctx.fmt(t), exact=False).locator("visible=true").count() > 0
    page.keyboard.press("Escape")
    return out


def ui_logout(ctx, role, p):
    # a separate login session: logging out ends the session, which must not be the shared one
    from .api import FrappeClient
    ctx._ensure_browser()
    bctx = ctx._browser.new_context(viewport={"width": 1440, "height": 900})
    bctx.add_cookies(FrappeClient(ctx.env, role).cookies_for_browser())
    page = bctx.new_page()
    page.goto(ctx.env.app_url("/"))
    ui.settle(page)
    page.locator("header button, nav button").filter(has_text=p.get("initials", "Q")).last.click()
    page.get_by_text("Log out", exact=True).click()
    page.wait_for_timeout(2500)
    out = {"route": ctx.env.strip_app(page.url),
           "storage_cleared": page.evaluate("localStorage.getItem('role')") is None}
    page.goto(ctx.env.app_url("/boqs"))
    ui.settle(page)
    out["deep_link_after_logout"] = ctx.env.strip_app(page.url)
    page.context.close()
    return out


def ui_company_detail(ctx, role, p):
    """Company page shows its details card, stats and the Projects/Contacts/Tasks tabs with counts."""
    page = ctx.page(role)
    route = (f"/contacts/contact?id={ctx.data['contacts']['sales']}" if p.get("route") == "contact"
             else f"/companies/company?id={ctx.data['companies']['sales']}")
    ui.goto(ctx, page, route)
    page.wait_for_timeout(1500)
    out = {}
    for t in p.get("texts", []):
        out[t] = page.get_by_text(t, exact=True).locator("visible=true").count() > 0
    return out


def ui_reports(ctx, role, p):
    page = ctx.page(role)
    ui.goto(ctx, page, p["path"])
    page.wait_for_timeout(2000)
    return {t: page.get_by_text(t, exact=False).locator("visible=true").count() > 0 for t in p["texts"]}


TOMORROW = (dt.date.today() + dt.timedelta(days=1)).isoformat()


def _task(admin, ctx, role, **kw):
    doc = {"title": "QA-Task-Flow", "type": "Call", "status": "Scheduled", "start_date": TODAY,
           "company": ctx.data["companies"]["sales"], "contact": ctx.data["contacts"]["sales"],
           "boq": ctx.data["boqs"]["sales"], "assigned_sales": ctx.env.email(role), "task_profile": "Sales"}
    doc.update(kw)
    return admin.insert("CRM Task", doc).data["name"]


def ui_task_reschedule(ctx, role, p):
    """Update Status -> Incomplete + reason + 'Re-schedule this task?' -> 'Schedule New Task' -> new task."""
    admin = ctx.client("admin")
    t = _task(admin, ctx, role)
    page = ctx.page(role)
    ui.goto(ctx, page, f"/tasks/task?id={t}")
    page.get_by_role("button", name="Update Status").first.click()
    d = ui.dialog(page)
    ui.choose(d, "Update Status To", p.get("status", "Incomplete"))
    if p.get("status", "Incomplete") == "Incomplete":
        ui.choose(d, "Reason", "Wants to reschedule")
    ui.fill(d, "Remarks", "QA first attempt")
    d.locator("button[role=checkbox], input[type=checkbox]").first.click()
    ui.click(d, "Confirm")
    page.wait_for_timeout(1500)
    d = ui.dialog(page)
    out = {"next_dialog": d.get_by_role("heading").first.inner_text().strip()}
    ui.choose(d, "Task Type", "Follow-up")
    ui.fill(d, "Date", TOMORROW)
    ui.fill(d, "Remarks", "QA-Rescheduled")
    ui.click(d, "Confirm")
    out["toast"] = bool(ui.toast(page, "New task scheduled"))
    old = admin.get_doc("CRM Task", t).data
    out.update(old_status=old["status"], old_reason=old.get("reason") or "")
    new = admin.get_list("CRM Task", fields=["name", "status", "type", "start_date", "company", "boq", "contact",
                                             "assigned_sales", "task_profile"],
                         filters=[["remarks", "=", "QA-Rescheduled"]]).data or []
    out["new_created"] = len(new) == 1
    if new:
        n = new[0]
        out.update(new_status=n["status"], new_type=n["type"], new_date_is_tomorrow=n["start_date"] == TOMORROW,
                   carries_company=n["company"] == old["company"], carries_project=n["boq"] == old["boq"],
                   carries_contact=n["contact"] == old["contact"], new_owner=ctx.unfmt(n["assigned_sales"]),
                   new_profile=n["task_profile"])
        for x in new:
            admin.delete("CRM Task", x["name"])
    admin.delete("CRM Task", t)
    return out


def ui_estimation_fields(ctx, role, p):
    """Open a row's edit form and switch Status through every option; record which fields show."""
    admin, boq = ctx.client("admin"), ctx.data["boqs"]["sales"]
    page = ctx.page(role)
    ui.goto(ctx, page, f"/boqs/boq?id={boq}")
    page.locator("tr").filter(has_text=f"{ctx.data['package']} {p['kind']}").first.locator("button").last.click()
    d = ui.dialog(page)
    box = ui._field(d, "Status").locator("select").first
    opts = [o.strip() for o in box.locator("option").all_inner_texts() if o.strip()]
    out = {"options": opts}
    for st in opts:
        box.select_option(label=st)
        page.wait_for_timeout(250)
        shown = []
        for f in ["Sub-Status", "Submission Deadline", "Latest Remarks", f"{p['kind']} Value"]:
            lab = d.locator("label").filter(has_text=re.compile(r"^\s*" + re.escape(f) + r"\s*\*?\s*$"))
            if lab.locator("visible=true").count():
                txt = lab.first.inner_text().strip()
                shown.append(f + ("*" if txt.endswith("*") else ""))
        out[st] = shown
    page.keyboard.press("Escape")
    return out


def ui_dup_old_boq(ctx, role, p):
    """New Project with the name of the OLDEST existing project: does the duplicate check catch it?"""
    admin = ctx.client("admin")
    oldest = admin.get_list("CRM BOQ", fields=["name"], order_by="creation asc", limit=1).data[0]["name"]
    newest_other = admin.get_list("CRM BOQ", fields=["name"], filters=[["boq_name", "not like", "QA-%"]],
                                  order_by="modified desc", limit=1).data[0]["name"]
    out = {}
    page = ctx.page(role)
    for label, name in (("recent_project", newest_other), ("oldest_project", oldest)):
        ui.goto(ctx, page, "/boqs")
        d = ui.open_fab(page, "Add New Project")
        ui.fill(d, "Project Name", name)
        ui.choose(d, "Company", ctx.data["companies"]["sales"])
        ui.choose(d, "Packages", ctx.data["package"])
        d.get_by_role("heading").first.click()
        ui.fill(d, "Project Submission Deadline", IN_A_WEEK)
        ui.choose(d, "City", "Delhi")
        ui.click(d, "Confirm")
        page.wait_for_timeout(2500)
        if ui.toast(page, "already exists", timeout=1500):
            out[label] = "duplicate_toast"
        elif page.get_by_role("dialog").locator("visible=true").count():
            out[label] = "dialog_still_open_server_error"
        else:
            out[label] = "saved"
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
    return out


def ui_task_row_buttons(ctx, role, p):
    """Desktop task lists: which button a row gets by date bucket and status."""
    admin = ctx.client("admin")
    made = {
        "today_scheduled": _task(admin, ctx, role, type="In Person Meeting", remarks="QA-row-1"),
        "today_completed": _task(admin, ctx, role, type="Virtual Meeting", status="Completed", remarks="QA-row-2"),
        "tomorrow_scheduled": _task(admin, ctx, role, type="Follow-up BOQ", start_date=TOMORROW, remarks="QA-row-3"),
    }
    page = ctx.page(role)
    out = {}
    for key, bucket, typ in (("today_scheduled", "Today - ", "In Person Meeting"),
                             ("today_completed", "Today - ", "Virtual Meeting"),
                             ("tomorrow_scheduled", "Tomorrow - ", "Follow-up BOQ")):
        ui.goto(ctx, page, "/tasks")
        page.get_by_text(re.compile("^" + re.escape(bucket))).first.click()
        page.wait_for_timeout(1500)
        out[key] = None
        for b in page.get_by_role("button").locator("visible=true").all():
            label = b.inner_text().strip()
            if label not in ("Update", "Go To Task", "Edit Task"):
                continue
            row = b.locator("xpath=ancestor::div[count(.//button)=1][last()]")
            if f"{typ} with" in row.inner_text():
                out[key] = label
                break
    for t in made.values():
        admin.delete("CRM Task", t)
    return out


# ------------------------------------------------------------------ end-to-end journeys
E2E_CO, E2E_CONTACT, E2E_EMAIL = "QA-E2E-Co", "QA-E2E-Contact", "qa-e2e-contact@nirmaan.test"


def _e2e_cleanup(admin):
    for dt_, f, v in [("CRM Task", "company", E2E_CO), ("CRM Contacts", "company", E2E_CO)]:
        for r in admin.get_list(dt_, fields=["name"], filters=[[f, "=", v]]).data or []:
            admin.delete(dt_, r["name"])
    admin.delete("CRM Contacts", E2E_EMAIL)
    admin.delete("CRM Company", E2E_CO)


def ui_e2e_sales_journey(ctx, role, p):
    """One salesperson, one browser session, the whole lead-to-follow-up journey:
    1 company -> 2 contact -> 3 company page -> 4 meeting task -> 5 Completed + follow-up -> 6 side effects.
    Each step is done on screen, then checked on the server as admin before the next step starts.
    If a step fails, its error is recorded and the journey stops, so the result shows WHERE it broke."""
    admin, me = ctx.client("admin"), ctx.env.email(role)
    _e2e_cleanup(admin)
    page = ctx.page(role)
    out, ids = {}, {}

    def step1_company():
        ui.goto(ctx, page, "/")
        d = ui.open_fab(page, "Add New Company")
        ui.fill(d, "Company Name", E2E_CO)
        ui.choose(d, "City", "Delhi")
        ui.choose(d, "Company Type", "End Client")
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        r = admin.get_doc("CRM Company", E2E_CO)
        return {"saved": r.ok, "owner": ctx.unfmt(r.data.get("assigned_sales")) if r.ok else None}

    def step2_contact():
        ui.goto(ctx, page, "/")
        d = ui.open_fab(page, "Add New Contact")
        ui.fill(d, "Name", E2E_CONTACT)
        ui.fill(d, "Mobile", "9000000021")
        ui.fill(d, "Email", E2E_EMAIL)
        ui.choose(d, "Company", E2E_CO)
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        r = admin.get_doc("CRM Contacts", E2E_EMAIL)
        return {"saved": r.ok, "company": r.data.get("company") if r.ok else None,
                "owner": ctx.unfmt(r.data.get("assigned_sales")) if r.ok else None}

    def step3_company_page():
        ui.goto(ctx, page, f"/companies/company?id={E2E_CO}")
        return {"opens": ctx.env.strip_app(page.url) == "/companies/company",
                "shows_name": page.get_by_text(E2E_CO).locator("visible=true").count() > 0}

    def step4_meeting():
        ui.goto(ctx, page, "/tasks")
        d = ui.open_fab(page, "Add New Task")
        ui.choose(d, "Task Type", "In Person Meeting")
        ui.fill(d, "Date", TODAY)
        ui.choose(d, "Company", E2E_CO)
        ui.choose(d, "Contact", E2E_CONTACT, typed=E2E_CONTACT)
        ui.fill(d, "Remarks", "QA-E2E-Meeting")
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        rows = admin.get_list("CRM Task", fields=["name", "status", "type", "assigned_sales", "company", "contact"],
                              filters=[["remarks", "=", "QA-E2E-Meeting"]]).data or []
        if rows:
            ids["meeting"] = rows[0]["name"]
        t = rows[0] if rows else {}
        return {"saved": len(rows) == 1, "status": t.get("status"), "type": t.get("type"),
                "owner": ctx.unfmt(t.get("assigned_sales")), "company": t.get("company"),
                "contact_linked": t.get("contact") == E2E_EMAIL}

    def step5_complete_and_follow_up():
        ui.goto(ctx, page, f"/tasks/task?id={ids['meeting']}")
        page.get_by_role("button", name="Update Status").first.click()
        d = ui.dialog(page)
        ui.choose(d, "Update Status To", "Completed")
        ui.fill(d, "Remarks", "QA-E2E-Met")
        d.locator("button[role=checkbox], input[type=checkbox]").first.click()  # Schedule a follow-up?
        ui.click(d, "Confirm")
        page.wait_for_timeout(1500)
        d = ui.dialog(page)
        nxt = d.get_by_role("heading").first.inner_text().strip()
        ui.choose(d, "Task Type", "Follow-up")
        ui.fill(d, "Date", TOMORROW)
        ui.fill(d, "Remarks", "QA-E2E-FollowUp")
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        meeting = admin.get_doc("CRM Task", ids["meeting"]).data
        new = admin.get_list("CRM Task", fields=["name", "status", "type", "start_date", "company", "contact",
                                                 "assigned_sales"],
                             filters=[["remarks", "=", "QA-E2E-FollowUp"]]).data or []
        if new:
            ids["follow_up"] = new[0]["name"]
        n = new[0] if new else {}
        return {"next_dialog": nxt, "meeting_status": meeting["status"], "follow_up_created": len(new) == 1,
                "follow_up_status": n.get("status"), "follow_up_type": n.get("type"),
                "follow_up_tomorrow": n.get("start_date") == TOMORROW, "same_company": n.get("company") == E2E_CO,
                "same_contact": n.get("contact") == E2E_EMAIL, "follow_up_owner": ctx.unfmt(n.get("assigned_sales"))}

    def step6_side_effects():
        co = admin.get_doc("CRM Company", E2E_CO).data
        ct = admin.get_doc("CRM Contacts", E2E_EMAIL).data
        mine = {r["name"] for r in ctx.client(role).get_list(
            "CRM Task", fields=["name"], filters=[["company", "=", E2E_CO]]).data or []}
        return {"company_last_meeting_today": co.get("last_meeting") == TODAY,
                "contact_last_meeting_today": ct.get("last_meeting") == TODAY,
                "sales_sees_meeting": ids.get("meeting") in mine, "sales_sees_follow_up": ids.get("follow_up") in mine}

    steps = [("1_company", step1_company), ("2_contact", step2_contact), ("3_company_page", step3_company_page),
             ("4_meeting", step4_meeting), ("5_complete_follow_up", step5_complete_and_follow_up),
             ("6_side_effects", step6_side_effects)]
    try:
        for key, fn in steps:
            try:
                out[key] = fn()
            except Exception as e:  # noqa: BLE001 - record where the journey stopped
                out[key] = {"error": f"{type(e).__name__}: {str(e)[:160]}"}
                out["stopped_at"] = key
                break
    finally:
        if page.get_by_role("dialog").count():
            page.keyboard.press("Escape")
        _e2e_cleanup(admin)
    return out


# ------------------------------------------------------------------ journey runner + more journeys
def _need(value, what):
    """Stop the journey with a clear message when an earlier step did not leave what this step needs."""
    if not value:
        raise AssertionError(f"missing from earlier step: {what}")
    return value


def _run_journey(steps, cleanup, pages=(), name=None):
    """Run (key, fn) steps in order. A step that raises is recorded as {'error': ...}, 'stopped_at' names it,
    and the journey ends there (later steps depend on it). cleanup() runs before and after, always."""
    import inspect
    name = name or inspect.stack()[1].function  # e.g. ui_e2e_bcs_margin, used for screenshot names
    out = {}
    cleanup()
    try:
        for key, fn in steps:
            try:
                out[key] = fn()
            except Exception as e:  # noqa: BLE001
                out[key] = {"error": f"{type(e).__name__}: {str(e)[:160]}"}
                out["stopped_at"] = key
                _screens(pages, f"{name or 'journey'}-{key}")
                break
    finally:
        for pg in pages:
            try:
                if pg.get_by_role("dialog").count():
                    pg.keyboard.press("Escape")
            except Exception:  # noqa: BLE001
                pass
        cleanup()
    return out


def _screens(pages, stem):
    """Save a screenshot of every page in the journey when a step breaks (results/e2e_screens/)."""
    from .config import QA_DIR
    out = QA_DIR / "results" / "e2e_screens"
    out.mkdir(parents=True, exist_ok=True)
    for i, pg in enumerate(pages):
        try:
            pg.screenshot(path=str(out / f"{stem}-{i}.png"), full_page=True)
        except Exception:  # noqa: BLE001
            pass


def _delete_where(admin, doctype, filters):
    for r in admin.get_list(doctype, fields=["name"], filters=filters).data or []:
        admin.delete(doctype, r["name"])


def _new_sales_task(ctx, page, task_type, day, company, contact_label, remarks):
    ui.goto(ctx, page, "/tasks")
    d = ui.open_fab(page, "Add New Task")
    ui.choose(d, "Task Type", task_type)
    ui.fill(d, "Date", day)
    ui.choose(d, "Company", company)
    ui.choose(d, "Contact", contact_label, typed=contact_label)
    ui.fill(d, "Remarks", remarks)
    ui.click(d, "Confirm")
    ui.dialog_closed(page)


def _task_by_remarks(ctx, admin, remarks):
    rows = admin.get_list("CRM Task", fields=["name", "status", "type", "start_date", "company", "contact", "boq",
                                              "assigned_sales", "task_profile", "reason"],
                          filters=[["remarks", "=", remarks]]).data or []
    return rows[0] if len(rows) == 1 else None


def _visible_button(page, name):
    return page.get_by_role("button", name=name, exact=True).locator("visible=true").count() > 0


# ---- Admin: assign a company to Sales A, Sales A works it, Admin reassigns it to Sales B
def ui_e2e_admin_reassign(ctx, role, p):
    admin = ctx.client("admin")
    co, email, contact = "QA-E2E-Admin-Co", "qa-e2e-admin-contact@nirmaan.test", "QA-E2E-Admin-Contact"
    pa, ps = ctx.page(role), ctx.page("sales")
    ids = {}

    def cleanup():
        _delete_where(admin, "CRM Task", [["company", "=", co]])
        _delete_where(admin, "CRM Contacts", [["company", "=", co]])
        admin.delete("CRM Contacts", email)
        admin.delete("CRM Company", co)

    def s1_admin_creates_for_sales():
        ui.goto(ctx, pa, "/")
        d = ui.open_fab(pa, "Add New Company")
        ui.fill(d, "Company Name", co)
        ui.choose(d, "City", "Delhi")
        ui.choose(d, "Company Type", "End Client")
        ui.choose(d, "Assigned Salesperson", "QA Sales", typed="QA Sales")
        ui.click(d, "Confirm")
        ui.dialog_closed(pa)
        r = admin.get_doc("CRM Company", co)
        return {"saved": r.ok, "owner": ctx.unfmt(r.data.get("assigned_sales")) if r.ok else None}

    def s2_sales_adds_contact():
        ui.goto(ctx, ps, "/")
        d = ui.open_fab(ps, "Add New Contact")
        ui.fill(d, "Name", contact)
        ui.fill(d, "Mobile", "9000000022")
        ui.fill(d, "Email", email)
        ui.choose(d, "Company", co)
        ui.click(d, "Confirm")
        ui.dialog_closed(ps)
        r = admin.get_doc("CRM Contacts", email)
        return {"saved": r.ok, "owner": ctx.unfmt(r.data.get("assigned_sales")) if r.ok else None}

    def s3_sales_schedules_call():
        _new_sales_task(ctx, ps, "Call", TODAY, co, contact, "QA-E2E-Admin-Call")
        t = _need(_task_by_remarks(ctx, admin, "QA-E2E-Admin-Call"), "the call task")
        ids["task"] = t["name"]
        return {"saved": True, "status": t["status"], "owner": ctx.unfmt(t["assigned_sales"])}

    def s4_admin_reassigns():
        ui.goto(ctx, pa, f"/companies/company?id={co}")
        pa.get_by_role("button", name="EDIT").locator("visible=true").first.click()
        d = ui.dialog(pa)
        title = d.get_by_role("heading").first.inner_text().strip()
        ui.choose(d, "Assigned Salesperson", "QA SalesTwo", typed="QA SalesTwo")
        ui.click(d, "Confirm")
        closed_first_try = ui.dialog_closed(pa, timeout=4000)
        nan_refused = False
        if not closed_first_try:
            # Today the edit form refuses an empty "Projects Per Month" ("Expected number, received nan");
            # a user has to type a number before the change saves. Record that, then do what the user does.
            nan_refused = pa.get_by_text("Expected number, received nan").locator("visible=true").count() > 0
            ui.fill(d, "Projects Per Month", "2")
            ui.click(d, "Confirm")
        return {"dialog": title, "saved_first_try": closed_first_try, "refused_empty_projects_per_month": nan_refused,
                "closed": ui.dialog_closed(pa),
                "company_owner": ctx.unfmt(admin.get_doc("CRM Company", co).data.get("assigned_sales"))}

    def s5_records_follow():
        return {"contact_owner": ctx.unfmt(admin.get_doc("CRM Contacts", email).data.get("assigned_sales")),
                "task_owner": ctx.unfmt(admin.get_doc("CRM Task", _need(ids.get("task"), "task id")).data["assigned_sales"])}

    def s6_who_sees_it():
        def sees(user):
            rows = ctx.client(user).get_list("CRM Task", fields=["name"], filters=[["company", "=", co]]).data or []
            return ids["task"] in {r["name"] for r in rows}
        pb = ctx.page("sales2")
        ui.goto(ctx, pb, f"/companies/company?id={co}")
        return {"sales2_sees_task": sees("sales2"), "sales_sees_task": sees("sales"),
                "sales2_company_page_shows_name": pb.get_by_text(co).locator("visible=true").count() > 0}

    return _run_journey([("1_admin_creates_for_sales", s1_admin_creates_for_sales),
                         ("2_sales_adds_contact", s2_sales_adds_contact),
                         ("3_sales_schedules_call", s3_sales_schedules_call),
                         ("4_admin_reassigns", s4_admin_reassigns),
                         ("5_records_follow", s5_records_follow),
                         ("6_who_sees_it", s6_who_sees_it)], cleanup, pages=(pa, ps))


# ---- Estimations: create an estimation task, complete it, and stay out of company screens
def ui_e2e_estimation_task(ctx, role, p):
    admin, page = ctx.client("admin"), ctx.page(role)
    tag = _tag(role)
    r1, r2 = f"QA-E2E-Est-{tag}", f"QA-E2E-Est-{tag}-Done"
    boq = ctx.data["boqs"]["sales"]
    ids = {}

    def cleanup():
        _delete_where(admin, "CRM Task", [["remarks", "like", f"QA-E2E-Est-{tag}%"]])

    def s1_new_estimation_task():
        ui.goto(ctx, page, "/tasks")
        d = ui.open_fab(page, "Add New Task")
        title = d.get_by_role("heading").first.inner_text().strip()
        ui.choose(d, "Project", boq)
        ui.choose(d, "Task Type", "Review")
        ui.fill(d, "Deadline", TODAY)
        ui.fill(d, "Remarks", r1)
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        t = _need(_task_by_remarks(ctx, admin, r1), "the estimation task")
        ids["task"] = t["name"]
        return {"dialog": title, "status": t["status"], "profile": t["task_profile"], "type": t["type"],
                "project": t["boq"], "owner": ctx.unfmt(t["assigned_sales"])}

    def s2_complete_it():
        ui.goto(ctx, page, f"/tasks/task?id={ids['task']}")
        page.get_by_role("button", name="Update Status").first.click()
        d = ui.dialog(page)
        title = d.get_by_role("heading").first.inner_text().strip()
        ui.choose(d, "Update Status To", "Completed")
        ui.fill(d, "Remarks", r2)
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        return {"dialog": title, "status": admin.get_doc("CRM Task", ids["task"]).data["status"]}

    def s3_task_list():
        names = {r["name"] for r in ctx.client(role).get_list(
            "CRM Task", fields=["name"], filters=[["title", "like", "QA-%"]]).data or []}
        mine = {r["name"] for r in ctx.client(role).get_list(
            "CRM Task", fields=["name"], filters=[["name", "=", ids["task"]]]).data or []}
        return {"sees_own_task": ids["task"] in mine, "sees_sales_task": ctx.data["tasks"]["sales"] in names}

    def s4_company_screens_blocked():
        ui.goto(ctx, page, "/companies")
        return {"companies_redirects_home": ctx.env.strip_app(page.url) == "/"}

    return _run_journey([("1_new_estimation_task", s1_new_estimation_task), ("2_complete_it", s2_complete_it),
                         ("3_task_list", s3_task_list), ("4_company_screens_blocked", s4_company_screens_blocked)],
                        cleanup, pages=(page,))


# ---- Sales creates a project, the package lead submits the BOQ, Sales marks it Won
def ui_e2e_project_estimation(ctx, role, p):
    admin, ps, pl = ctx.client("admin"), ctx.page(role), ctx.page("est_lead")
    name, pkg = "QA-E2E-BOQ", ctx.data["package"]
    row = f"{name} - {pkg} BOQ"

    def cleanup():
        _delete_where(admin, "CRM Task", [["boq", "=", name]])
        _delete_where(admin, "CRM Project Estimation", [["parent_project", "=", name]])
        admin.delete("CRM BOQ", name)

    def s1_sales_creates_project():
        ui.goto(ctx, ps, "/")
        d = ui.open_fab(ps, "Add New Project")
        ui.fill(d, "Project Name", name)
        ui.choose(d, "Company", ctx.data["companies"]["sales"])
        ui.choose(d, "Packages", pkg)
        d.get_by_role("heading").first.click()  # close the multi-select menu
        ui.fill(d, "Project Submission Deadline", IN_A_WEEK)
        ui.choose(d, "City", "Delhi")
        ui.click(d, "Confirm")
        ui.dialog_closed(ps)
        b = _need(admin.get_doc("CRM BOQ", name).data if admin.get_doc("CRM BOQ", name).ok else None, "the project")
        rows = admin.get_list("CRM Project Estimation", fields=["document_type", "assigned_to"],
                              filters=[["parent_project", "=", name]]).data or []
        return {"status": b["boq_status"], "owner": ctx.unfmt(b["assigned_sales"]),
                "estimation_rows": sorted(f"{x['document_type']}:{ctx.unfmt(x['assigned_to'])}" for x in rows)}

    def s2_lead_submits_boq():
        ui.goto(ctx, pl, f"/boqs/boq?id={name}")
        pl.locator("tr").filter(has_text=f"{pkg} BOQ").first.locator("button").last.click()
        d = ui.dialog(pl)
        ui.choose(d, "Status", "BOQ Submitted")
        ui.fill(d, "BOQ Value", "75")
        ui.click(d, "Save Changes")
        ui.dialog_closed(pl)
        e = admin.get_doc("CRM Project Estimation", row).data
        return {"row_status": e["status"], "row_value": float(e["value"] or 0)}

    def s3_project_rolls_up():
        b = admin.get_doc("CRM BOQ", name).data
        return {"project_status": b["boq_status"], "project_value": str(b["boq_value"])}

    def s4_sales_marks_won():
        ui.goto(ctx, ps, f"/boqs/boq?id={name}")
        ps.get_by_role("button", name="Project Status").locator("visible=true").first.click()
        d = ui.dialog(ps)
        ui.choose(d, "Update Status", "Won")
        ui.click(d, "Confirm")
        ui.dialog_closed(ps)
        b = admin.get_doc("CRM BOQ", name).data
        return {"project_status": b["boq_status"], "deal_status": b.get("deal_status")}

    def s5_who_sees_it():
        def sees(user):
            rows = ctx.client(user).get_list("CRM BOQ", fields=["name"], filters=[["name", "=", name]]).data or []
            return len(rows) == 1
        return {"sales_sees_project": sees(role), "est_lead_sees_project": sees("est_lead")}

    return _run_journey([("1_sales_creates_project", s1_sales_creates_project),
                         ("2_lead_submits_boq", s2_lead_submits_boq), ("3_project_rolls_up", s3_project_rolls_up),
                         ("4_sales_marks_won", s4_sales_marks_won), ("5_who_sees_it", s5_who_sees_it)],
                        cleanup, pages=(ps, pl))


# ---- Sales: a meeting that didn't happen -> Incomplete with reason -> rescheduled
def ui_e2e_incomplete_reschedule(ctx, role, p):
    admin, page = ctx.client("admin"), ctx.page(role)
    co, r1, r2 = ctx.data["companies"]["sales"], "QA-E2E-Resched-1", "QA-E2E-Resched-2"
    ids = {}

    def cleanup():
        _delete_where(admin, "CRM Task", [["remarks", "like", "QA-E2E-Resched%"]])
        _delete_where(admin, "CRM Task", [["remarks", "=", "QA-E2E-Resched-why"]])

    def s1_schedule_meeting():
        _new_sales_task(ctx, page, "In Person Meeting", TODAY, co, "QA-Contact", r1)
        t = _need(_task_by_remarks(ctx, admin, r1), "the meeting")
        ids["old"] = t["name"]
        return {"status": t["status"], "type": t["type"], "owner": ctx.unfmt(t["assigned_sales"])}

    def s2_mark_incomplete():
        ui.goto(ctx, page, f"/tasks/task?id={ids['old']}")
        page.get_by_role("button", name="Update Status").first.click()
        d = ui.dialog(page)
        ui.choose(d, "Update Status To", "Incomplete")
        ui.choose(d, "Reason", "Wants to reschedule")
        ui.fill(d, "Remarks", "QA-E2E-Resched-why")
        d.locator("button[role=checkbox], input[type=checkbox]").first.click()  # Re-schedule this task?
        ui.click(d, "Confirm")
        page.wait_for_timeout(1500)
        d = ui.dialog(page)
        ids["next_dialog"] = d.get_by_role("heading").first.inner_text().strip()
        old = admin.get_doc("CRM Task", ids["old"]).data
        return {"next_dialog": ids["next_dialog"], "old_status": old["status"], "old_reason": old.get("reason") or ""}

    def s3_reschedule():
        d = ui.dialog(page)
        prefilled = ui._field(d, "Task Type").inner_text().replace("Task Type", "").replace("*", "").strip()
        if prefilled != "In Person Meeting":  # the dialog copies the old task's type; re-picking it is not possible
            ui.choose(d, "Task Type", "In Person Meeting")
        ui.fill(d, "Date", TOMORROW)
        ui.fill(d, "Remarks", r2)
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        old = admin.get_doc("CRM Task", ids["old"]).data
        n = _need(_task_by_remarks(ctx, admin, r2), "the rescheduled meeting")
        ids["new"] = n["name"]
        return {"type_prefilled_from_old": prefilled, "new_status": n["status"], "new_type": n["type"],
                "new_tomorrow": n["start_date"] == TOMORROW,
                "same_company": n["company"] == old["company"], "same_contact": n["contact"] == old["contact"],
                "new_owner": ctx.unfmt(n["assigned_sales"])}

    def s4_task_pages():
        ui.goto(ctx, page, f"/tasks/task?id={ids['old']}")
        old_actions = _visible_button(page, "Update Status")
        ui.goto(ctx, page, f"/tasks/task?id={ids['new']}")
        return {"old_task_has_update": old_actions, "new_task_has_update": _visible_button(page, "Update Status")}

    def s5_sales_list():
        mine = {r["name"] for r in ctx.client(role).get_list(
            "CRM Task", fields=["name"], filters=[["name", "in", [ids["old"], ids["new"]]]]).data or []}
        return {"sees_old": ids["old"] in mine, "sees_new": ids["new"] in mine}

    return _run_journey([("1_schedule_meeting", s1_schedule_meeting), ("2_mark_incomplete", s2_mark_incomplete),
                         ("3_reschedule", s3_reschedule), ("4_task_pages", s4_task_pages),
                         ("5_sales_list", s5_sales_list)], cleanup, pages=(page,))


# ================================================================== cross-feature journeys, wave 2
# Shared UI steps (each mirrors what a user clicks; the journeys chain them).
def _ui_new_company(ctx, page, name, salesperson=None):
    ui.goto(ctx, page, "/")
    d = ui.open_fab(page, "Add New Company")
    ui.fill(d, "Company Name", name)
    ui.choose(d, "City", "Delhi")
    ui.choose(d, "Company Type", "End Client")
    if salesperson:
        ui.choose(d, "Assigned Salesperson", salesperson, typed=salesperson)
    ui.click(d, "Confirm")
    ui.dialog_closed(page)


def _ui_new_contact(ctx, page, name, email, company, mobile="9000000041"):
    ui.goto(ctx, page, "/")
    d = ui.open_fab(page, "Add New Contact")
    ui.fill(d, "Name", name)
    ui.fill(d, "Mobile", mobile)
    ui.fill(d, "Email", email)
    ui.choose(d, "Company", company)
    ui.click(d, "Confirm")
    ui.dialog_closed(page)


def _ui_new_project(ctx, page, name, company, pkg, bcs=False):
    ui.goto(ctx, page, "/")
    d = ui.open_fab(page, "Add New Project")
    ui.fill(d, "Project Name", name)
    ui.choose(d, "Company", company)
    ui.choose(d, "Packages", pkg)
    d.get_by_role("heading").first.click()  # close the multi-select menu
    if bcs:
        ui.check(d, "Create BCS tasks for selected packages")
    ui.fill(d, "Project Submission Deadline", IN_A_WEEK)
    ui.choose(d, "City", "Delhi")
    ui.click(d, "Confirm")
    ui.dialog_closed(page)


def _ui_edit_row(ctx, page, project, pkg, kind, status, value=None, sub_status=None):
    """Pencil on the '<pkg> <kind>' estimation row of a project -> set status (and value) -> Save Changes."""
    ui.goto(ctx, page, f"/boqs/boq?id={project}")
    row = page.locator("tr").filter(has_text=f"{pkg} {kind}").first
    row.wait_for(state="visible", timeout=20000)
    for attempt in range(2):  # the first click can land before the page has wired its handlers
        row.locator("button").last.click()
        try:
            d = ui.dialog(page)
            break
        except Exception:  # noqa: BLE001
            if attempt:
                raise
            page.wait_for_timeout(1500)
    ui.choose(d, "Status", status)
    page.wait_for_timeout(300)
    if _ui_field_visible(d, "Sub-Status"):  # required for In-Progress / Revision Pending
        ui.select_native(d, "Sub-Status", sub_status or "WIP")
    if _ui_field_visible(d, "Submission Deadline"):
        box = ui._field(d, "Submission Deadline").locator("input[type=date]").first
        if not box.input_value():
            box.fill(IN_A_WEEK)
    if value is not None:
        ui.fill(d, f"{kind} Value", str(value))
    ui.click(d, "Save Changes")
    if not ui.dialog_closed(page, timeout=5000):
        raise AssertionError("estimation form did not save: " + d.inner_text()[:200].replace("\n", " | "))


def _ui_field_visible(d, label):
    return d.locator("label").filter(has_text=re.compile(r"^\s*" + re.escape(label) + r"\s*\*?\s*$")).locator(
        "visible=true").count() > 0


def _row(admin, project, pkg, kind):
    return admin.get_doc("CRM Project Estimation", f"{project} - {pkg} {kind}").data or {}


def _stat(page, title):
    """Number on a stats card such as '01 / Hot Deals'."""
    card = page.get_by_text(title, exact=True).locator("visible=true").first.locator("xpath=..")
    m = re.search(r"\d+", card.inner_text())
    return int(m.group()) if m else None


def _login_via_form(ctx, email, password):
    """Sign in through the real login form in a new browser context (not the shared logged-out page).
    Returns the page, left wherever the app sent the user."""
    form = {"email_placeholder": "you@company.com", "password_placeholder": "Enter your password",
            "submit": "Sign in"}
    form.update(ctx.env.raw.get("login_form", {}))
    ctx._ensure_browser()
    page = ctx._browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    page.set_default_timeout(15000)
    page.set_default_navigation_timeout(45000)  # a new session loads the whole app cold; late in a long run that can pass 15 s
    page.goto(ctx.env.base_url + ctx.env.login_path)
    ui.settle(page, 500)
    page.get_by_placeholder(form["email_placeholder"]).fill(email)
    page.get_by_placeholder(form["password_placeholder"]).fill(password)
    page.get_by_role("button", name=form["submit"]).click()
    page.wait_for_timeout(3000)
    page.wait_for_load_state("networkidle", timeout=45000)
    for _ in range(20):
        if _stored_role(page) or "/login" in page.url:
            break
        page.wait_for_timeout(500)
    return page


def _spa_navigate(ctx, page, route):
    """Move inside the open app without reloading it (what clicking a menu link does)."""
    path = ctx.env.app_url(route).split("://", 1)[-1]
    path = path[path.find("/"):]
    page.evaluate("p => { history.pushState({}, '', p); dispatchEvent(new PopStateEvent('popstate')); }", path)
    page.wait_for_timeout(1500)
    return ctx.env.strip_app(page.url)


def _stored_role(page):
    """localStorage role, or None while the page is still navigating (e.g. the redirect after login)."""
    try:
        return page.evaluate("localStorage.getItem('role')")
    except Exception:  # noqa: BLE001 - "Execution context was destroyed" during a navigation
        return None


def _wait_role(page, want, tries=20):
    page.wait_for_load_state("networkidle", timeout=45000)
    for _ in range(tries):
        if _stored_role(page) == want:
            return True
        page.wait_for_timeout(500)
    return False


# ---- J1 Admin onboards a salesperson, the person works, Admin changes their role (and what follows)
def ui_e2e_team_onboarding(ctx, role, p):
    admin, pa = ctx.client("admin"), ctx.page(role)
    email, co, pw = "qa.e2e.newuser@nirmaan.test", "QA-E2E-NewUser-Co", ctx.env.password + "x"
    name = "QA E2ENew"
    people, role_field = ctx.env.names.get("people_table", "CRM Users"), ctx.env.names.get("people_role_field", "nirmaan_role_name")
    st, shots = {}, [pa]

    def cleanup():
        if st.get("page"):
            try:
                st["page"].context.close()
            except Exception:  # noqa: BLE001
                pass
            st["page"] = None
        try:
            if pa.get_by_role("dialog").count():
                pa.keyboard.press("Escape")
        except Exception:  # noqa: BLE001
            pass
        _delete_where(admin, "CRM Company", [["name", "=", co]])
        _delete_where(admin, people, [["email", "=", email]])
        admin.delete("User", email)

    def change_role(profile_key):
        ui.goto(ctx, pa, f"/team?memberId={_need(st.get('member'), 'CRM profile row')}")
        pa.get_by_role("button", name="Edit", exact=True).locator("visible=true").first.click()
        lab = pa.locator("label").filter(has_text=re.compile(r"^\s*Designation\s*$")).locator("visible=true").first
        box = lab.locator("xpath=ancestor::div[.//input][1]")
        box.locator("[class*='react-select__control']").first.click()
        pa.wait_for_timeout(600)
        pa.locator("[id*='-option-']").filter(
            has_text=re.compile("^" + re.escape(ctx.env.roles[profile_key]) + "$")).first.click()
        pa.get_by_role("button", name="Save", exact=True).locator("visible=true").first.click()
        pa.wait_for_timeout(2000)
        u = admin.get_doc("User", email).data
        row = admin.get_doc(people, st["member"]).data
        return {"profile": ctx.unfmt(u.get("role_profile_name")), "crm_role": ctx.unfmt(row.get(role_field))}

    def s1_admin_creates_user():
        ui.goto(ctx, pa, "/team")
        pa.get_by_role("button", name="Add New CRM User").locator("visible=true").first.click()
        d = ui.dialog(pa)
        ui.fill(d, "First Name", "QA")
        ui.fill(d, "Last Name", "E2ENew")
        ui.fill(d, "Mobile Number", "9000000031")
        ui.fill(d, "Email Address", email)
        ui.choose(d, "Role Profile", ctx.env.roles["sales"])
        ui.click(d, "Create User")
        ui.dialog_closed(pa)
        u = _need(admin.get_doc("User", email).data if admin.get_doc("User", email).ok else None, "the new user")
        rows = admin.get_list(people, fields=["name", role_field], filters=[["email", "=", email]]).data or []
        st["member"] = rows[0]["name"] if rows else None
        ui.goto(ctx, pa, "/team")
        return {"user_created": True, "profile": ctx.unfmt(u.get("role_profile_name")),
                "crm_profile_row": bool(rows), "crm_role": ctx.unfmt(rows[0][role_field]) if rows else None,
                "listed_on_my_team": pa.get_by_text(name, exact=True).locator("visible=true").count() > 0}

    def s2_new_user_signs_in():
        # The real user gets a reset link by email; the test sets a password instead (setup, not a user step).
        _need(admin.update("User", email, {"new_password": pw}).ok, "setting the new user's password")
        st["page"] = page = _login_via_form(ctx, email, pw)
        shots.append(page)
        landed = ctx.env.strip_app(page.url)
        ui.goto(ctx, page, "/companies")
        return {"login_form_lands_on": landed, "role_in_app": ctx.unfmt(page.evaluate("localStorage.getItem('role')")),
                "companies_opens": ctx.env.strip_app(page.url) == "/companies"}

    def s3_new_user_adds_company():
        _ui_new_company(ctx, st["page"], co)
        r = admin.get_doc("CRM Company", co)
        return {"saved": r.ok, "owner_is_new_user": r.ok and r.data.get("assigned_sales") == email}

    def s4_admin_opens_member_page():
        ui.goto(ctx, pa, f"/team?memberId={st['member']}")
        tabs = [t.strip() for t in pa.get_by_role("tab").locator("visible=true").all_inner_texts()]
        return {"tabs": tabs, "shows_email": pa.get_by_text(email).locator("visible=true").count() > 0}

    def s5_admin_changes_role():
        return change_role("est_user")

    def s6_open_session_after_role_change():
        # The person did not log out: their open app still holds the old role until it reloads.
        page = st["page"]
        out = {"role_in_open_app": ctx.unfmt(page.evaluate("localStorage.getItem('role')")),
               "menu_move_to_contacts": _spa_navigate(ctx, page, "/contacts")}
        page.goto(ctx.env.app_url("/companies"), timeout=45000)   # reload straight onto a Sales page
        ui.settle(page)
        out["first_reload_on_companies"] = ctx.env.strip_app(page.url)
        out["role_after_reload"] = ctx.unfmt(page.evaluate("localStorage.getItem('role')"))
        ui.goto(ctx, page, "/companies")
        out["second_load_on_companies"] = ctx.env.strip_app(page.url)
        page.context.close()
        st["page"] = None
        return out

    def s7_sign_in_again():
        st["page"] = page = _login_via_form(ctx, email, pw)
        _wait_role(page, ctx.env.roles["est_user"])
        ui.goto(ctx, page, "/companies")
        out = {"role_in_app": ctx.unfmt(page.evaluate("localStorage.getItem('role')")),
               "companies_redirects_home": ctx.env.strip_app(page.url) == "/"}
        page.context.close()
        st["page"] = None
        return out

    def s8_their_company_afterwards():
        before = ctx.unfmt(admin.get_doc("CRM Company", co).data.get("assigned_sales"))
        ui.goto(ctx, pa, f"/companies/company?id={co}")
        pa.get_by_role("button", name="EDIT").locator("visible=true").first.click()
        d = ui.dialog(pa)
        offered = name in ui.options(d, "Assigned Salesperson", "QA")
        if not ui.dialog_closed(pa, timeout=1000):
            ui.choose(d, "Assigned Salesperson", "QA Sales", typed="QA Sales")
            ui.click(d, "Confirm")
            if not ui.dialog_closed(pa, timeout=4000):   # empty Projects Per Month is refused (see E2E-ADMIN-001)
                ui.fill(d, "Projects Per Month", "2")
                ui.click(d, "Confirm")
        else:
            raise AssertionError("the Edit Company dialog closed while reading the salesperson list")
        return {"still_owned_by_member": before == email, "member_offered_as_salesperson": offered,
                "closed": ui.dialog_closed(pa),
                "company_owner_after_reassign": ctx.unfmt(admin.get_doc("CRM Company", co).data.get("assigned_sales"))}

    def s9_promote_to_lead():
        out = change_role("est_lead")
        ui.goto(ctx, pa, "/team/packages")
        pa.get_by_role("button", name="Add Package").first.click()
        d = ui.dialog(pa)
        out["offered_as_package_lead"] = name in ui.options(d, "Assigned Estimation Lead", "QA")
        for _ in range(2):
            if pa.get_by_role("dialog").count():
                pa.keyboard.press("Escape")
        return out

    return _run_journey([("1_admin_creates_user", s1_admin_creates_user), ("2_new_user_signs_in", s2_new_user_signs_in),
                         ("3_new_user_adds_company", s3_new_user_adds_company),
                         ("4_admin_opens_member_page", s4_admin_opens_member_page),
                         ("5_admin_changes_role", s5_admin_changes_role),
                         ("6_open_session_after_role_change", s6_open_session_after_role_change),
                         ("7_sign_in_again", s7_sign_in_again),
                         ("8_their_company_afterwards", s8_their_company_afterwards),
                         ("9_promote_to_lead", s9_promote_to_lead)], cleanup, pages=shots)


# ---- J14 Sign in, work, sign out: the session really ends; a login without a CRM role gets nothing
def ui_e2e_auth_session(ctx, role, p):
    import requests
    st, shots = {}, []

    def cleanup():
        for k in ("page", "norole_page"):
            if st.get(k):
                try:
                    st[k].context.close()
                except Exception:  # noqa: BLE001
                    pass
                st[k] = None

    def s1_sign_in_form():
        st["page"] = page = _login_via_form(ctx, ctx.env.email(role), ctx.env.password)
        shots.append(page)
        return {"lands_on": ctx.env.strip_app(page.url),
                "role_in_app": ctx.unfmt(page.evaluate("localStorage.getItem('role')"))}

    def s2_work():
        page = st["page"]
        ui.goto(ctx, page, "/companies")
        sees_company = page.get_by_text(ctx.data["companies"]["sales"]).locator("visible=true").count() > 0
        ui.goto(ctx, page, "/team")
        return {"companies_opens": True, "sees_own_qa_company": sees_company,
                "admin_page_sends_home": ctx.env.strip_app(page.url) == "/"}

    def s3_log_out():
        page = st["page"]
        st["sid"] = next((c["value"] for c in page.context.cookies() if c["name"] == "sid"), None)
        _need(st["sid"], "a session cookie")
        ui.goto(ctx, page, "/")
        page.locator("header button, nav button").filter(has_text="Q").last.click()
        page.get_by_text("Log out", exact=True).click()
        page.wait_for_timeout(2500)
        return {"route": ctx.env.strip_app(page.url),
                "storage_cleared": page.evaluate("localStorage.getItem('role')") is None}

    def s4_old_session_refused():
        page = st["page"]
        ui.goto(ctx, page, "/boqs")
        r = requests.get(ctx.env.base_url + "/api/method/frappe.auth.get_logged_user",
                         cookies={"sid": st["sid"]}, timeout=30)
        user = (r.json() or {}).get("message") if r.ok else None
        d = requests.get(ctx.env.base_url + "/api/resource/CRM Company", cookies={"sid": st["sid"]},
                         params={"limit_page_length": 1}, timeout=30)
        return {"deep_link_after_logout": ctx.env.strip_app(page.url),
                "old_cookie_is_logged_in": bool(user) and user != "Guest",
                "old_cookie_reads_companies": d.ok and bool((d.json() or {}).get("data"))}

    def s5_no_role_login():
        st["norole_page"] = page = _login_via_form(ctx, ctx.env.email("norole"), ctx.env.password)
        shots.append(page)
        nav = [t.strip() for t in page.locator("nav a, aside a").locator("visible=true").all_inner_texts() if t.strip()]
        c = ctx.client("norole")
        return {"lands_on": ctx.env.strip_app(page.url), "role_in_app": page.evaluate("localStorage.getItem('role')") or "",
                "menu_items": nav,
                "server_gives_companies": c.get_list("CRM Company", fields=["name"]).ok}

    return _run_journey([("1_sign_in_form", s1_sign_in_form), ("2_work", s2_work), ("3_log_out", s3_log_out),
                         ("4_old_session_refused", s4_old_session_refused), ("5_no_role_login", s5_no_role_login)],
                        cleanup, pages=shots)


# ---- J2 Package lead routing: a package decides who estimates; changing the lead affects only new projects
def ui_e2e_package_routing(ctx, role, p):
    admin, pa, ps, pl = ctx.client("admin"), ctx.page(role), ctx.page("sales"), ctx.page("est_lead")
    pkg, p1, p2 = "QA-E2E-Pkg", "QA-E2E-Pkg-BOQ1", "QA-E2E-Pkg-BOQ2"
    st = {}

    def cleanup():
        for proj in (p1, p2):
            _delete_where(admin, "CRM Task", [["boq", "=", proj]])
            _delete_where(admin, "CRM Project Estimation", [["parent_project", "=", proj]])
            admin.delete("CRM BOQ", proj)
        admin.delete("CRM BOQ Package", pkg)

    def active(member):
        """'Active Projects' for a member in the lead's Team Task Allocation table."""
        ui.goto(ctx, pl, "/")
        pl.wait_for_timeout(1500)
        row = pl.get_by_text(member, exact=True).locator("visible=true").first.locator("xpath=ancestor::tr[1]")
        m = re.findall(r"\d+", row.inner_text())
        return int(m[0]) if m else None

    def lead_of(proj):
        return ctx.unfmt(_row(admin, proj, pkg, "BOQ").get("assigned_to"))

    def s1_admin_adds_package():
        st["lead_before"], st["lead2_before"] = active("QA EstLead"), active("QA EstLeadTwo")
        ui.goto(ctx, pa, "/team/packages")
        pa.get_by_role("button", name="Add Package").first.click()
        d = ui.dialog(pa)
        ui.fill(d, "Package Name", pkg)
        ui.choose(d, "Assigned Estimation Lead", "QA EstLead", typed="QA")
        ui.click(d, "Save")
        pa.wait_for_timeout(1500)
        r = admin.get_doc("CRM BOQ Package", pkg)
        return {"saved": r.ok, "lead": ctx.unfmt((r.data or {}).get("assigned_lead"))}

    def s2_sales_project_routes_to_lead():
        _ui_new_project(ctx, ps, p1, ctx.data["companies"]["sales"], pkg)
        return {"row_assigned_to": lead_of(p1)}

    def s3_lead_sees_it_on_home():
        now = active("QA EstLead")
        return {"lead_active_projects_up_by_1": None not in (now, st["lead_before"]) and now - st["lead_before"] == 1}

    def s4_admin_changes_lead():
        ui.goto(ctx, pa, "/team/packages")
        pa.get_by_text(pkg, exact=True).first.locator("xpath=ancestor::*[.//button][1]").locator("button").first.click()
        d = ui.dialog(pa)
        ui.choose(d, "Assigned Estimation Lead", "QA EstLeadTwo", typed="QA EstLeadTwo")
        ui.click(d, "Save")
        pa.wait_for_timeout(1500)
        return {"lead": ctx.unfmt(admin.get_doc("CRM BOQ Package", pkg).data.get("assigned_lead"))}

    def s5_old_and_new_projects():
        _ui_new_project(ctx, ps, p2, ctx.data["companies"]["sales"], pkg)
        return {"old_project_row": lead_of(p1), "new_project_row": lead_of(p2)}

    def s6_new_estimator_sees_it():
        lead, lead2 = active("QA EstLead"), active("QA EstLeadTwo")
        return {"new_lead_active_projects_up_by_1": None not in (lead2, st["lead2_before"]) and lead2 - st["lead2_before"] == 1,
                "old_lead_keeps_first_project": None not in (lead, st["lead_before"]) and lead - st["lead_before"] == 1}

    return _run_journey([("1_admin_adds_package", s1_admin_adds_package),
                         ("2_sales_project_routes_to_lead", s2_sales_project_routes_to_lead),
                         ("3_lead_sees_it_on_home", s3_lead_sees_it_on_home),
                         ("4_admin_changes_lead", s4_admin_changes_lead),
                         ("5_old_and_new_projects", s5_old_and_new_projects),
                         ("6_new_estimator_sees_it", s6_new_estimator_sees_it)], cleanup, pages=(pa, ps, pl))


# ---- J3 Project with BCS: deadline cascade -> BOQ value -> BCS value -> margin -> Won
def ui_e2e_bcs_margin(ctx, role, p):
    admin, ps, pl, pa = ctx.client("admin"), ctx.page(role), ctx.page("est_lead"), ctx.page("admin")
    name, pkg = "QA-E2E-BCS", ctx.data["package"]
    new_deadline = (dt.date.today() + dt.timedelta(days=10)).isoformat()

    def cleanup():
        _delete_where(admin, "CRM Task", [["boq", "=", name]])
        _delete_where(admin, "CRM Project Estimation", [["parent_project", "=", name]])
        admin.delete("CRM BOQ", name)

    def s1_sales_creates_with_bcs():
        _ui_new_project(ctx, ps, name, ctx.data["companies"]["sales"], pkg, bcs=True)
        rows = admin.get_list("CRM Project Estimation", fields=["document_type"], filters=[["parent_project", "=", name]]).data or []
        return {"rows": sorted(r["document_type"] for r in rows)}

    def s2_sales_moves_deadline():
        ui.goto(ctx, ps, f"/boqs/boq?id={name}")
        ps.get_by_role("button", name="Edit Project Details").locator("visible=true").first.click()
        d = ui.dialog(ps)
        ui.fill(d, "Project Submission Deadline", new_deadline)
        ui.click(d, "Confirm")
        ps.wait_for_timeout(800)
        asked = ps.get_by_text("Update Linked Project Estimations?").locator("visible=true").count() > 0
        if asked:
            ps.get_by_role("button", name="Yes, update all").locator("visible=true").last.click()
        ui.dialog_closed(ps)
        return {"asked_to_cascade": asked,
                "boq_row_deadline_moved": _row(admin, name, pkg, "BOQ").get("deadline") == new_deadline,
                "bcs_row_deadline_moved": _row(admin, name, pkg, "BCS").get("deadline") == new_deadline}

    def s3_lead_submits_boq():
        _ui_edit_row(ctx, pl, name, pkg, "BOQ", "BOQ Submitted", 100)
        b = admin.get_doc("CRM BOQ", name).data
        return {"project_status": b["boq_status"], "project_value": str(b["boq_value"])}

    def s4_lead_completes_bcs():
        _ui_edit_row(ctx, pl, name, pkg, "BCS", "Done", 80)
        r = _row(admin, name, pkg, "BCS")
        b = admin.get_doc("CRM BOQ", name).data
        return {"bcs_status": r.get("status"), "bcs_value": float(r.get("value") or 0),
                "project_value_unchanged": str(b["boq_value"])}

    def s5_who_sees_margin():
        ui.goto(ctx, pa, f"/boqs/boq?id={name}")
        admin_sees = pa.get_by_text("Profit: 20.0%").locator("visible=true").count() > 0
        ui.goto(ctx, ps, f"/boqs/boq?id={name}")
        return {"admin_sees_profit_20": admin_sees,
                "sales_sees_margin_tile": ps.get_by_text("Margin", exact=True).locator("visible=true").count() > 0}

    def s6_sales_marks_won():
        ui.goto(ctx, ps, f"/boqs/boq?id={name}")
        ps.get_by_role("button", name="Project Status").locator("visible=true").first.click()
        d = ui.dialog(ps)
        ui.choose(d, "Update Status", "Won")
        ui.click(d, "Confirm")
        ui.dialog_closed(ps)
        b = admin.get_doc("CRM BOQ", name).data
        return {"project_status": b["boq_status"], "deal_status": b.get("deal_status")}

    return _run_journey([("1_sales_creates_with_bcs", s1_sales_creates_with_bcs),
                         ("2_sales_moves_deadline", s2_sales_moves_deadline),
                         ("3_lead_submits_boq", s3_lead_submits_boq), ("4_lead_completes_bcs", s4_lead_completes_bcs),
                         ("5_who_sees_margin", s5_who_sees_margin), ("6_sales_marks_won", s6_sales_marks_won)],
                        cleanup, pages=(ps, pl, pa))


# ---- J4 Unknown contact: log a task before knowing the person, then fix it two ways
def ui_e2e_unknown_contact(ctx, role, p):
    admin, page = ctx.client("admin"), ctx.page(role)
    co = "QA-E2E-Unk-Co"
    c1, c2 = "qa-e2e-unk-1@nirmaan.test", "qa-e2e-unk-2@nirmaan.test"
    st = {}

    def cleanup():
        _delete_where(admin, "CRM Task", [["company", "=", co]])
        _delete_where(admin, "CRM Contacts", [["company", "=", co]])
        admin.delete("CRM Company", co)

    def s1_company_without_contacts():
        _ui_new_company(ctx, page, co)
        n = len(admin.get_list("CRM Contacts", fields=["name"], filters=[["company", "=", co]]).data or [])
        return {"company_saved": admin.get_doc("CRM Company", co).ok, "contacts": n}

    def s2_task_with_unknown():
        _new_sales_task(ctx, page, "Call", TODAY, co, "Unknown", "QA-E2E-Unk-1")
        t = _need(_task_by_remarks(ctx, admin, "QA-E2E-Unk-1"), "the Unknown task")
        st["t1"] = t["name"]
        return {"saved": True, "contact": t["contact"]}

    def s3_resolve_by_new_contact():
        ui.goto(ctx, page, f"/tasks/task?id={st['t1']}")
        page.get_by_role("button", name="Update Status").first.click()
        d = ui.dialog(page)
        d.get_by_role("button", name=re.compile("Resolve Contact")).first.click()
        page.wait_for_timeout(500)
        ui.fill(d, "Name", "QA-E2E-Unk-One")
        ui.fill(d, "Mobile", "9000000051")
        ui.fill(d, "Email", c1)
        d.get_by_role("button", name="Save Contact").click()
        page.wait_for_timeout(1500)
        t = admin.get_doc("CRM Task", st["t1"]).data
        ct = admin.get_doc("CRM Contacts", c1)
        return {"task_contact_is_new": t["contact"] == c1, "contact_saved": ct.ok,
                "contact_company": (ct.data or {}).get("company"),
                "contact_owner": ctx.unfmt((ct.data or {}).get("assigned_sales"))}

    def s4_then_complete():
        d = ui.dialog(page)
        ui.choose(d, "Update Status To", "Completed")
        ui.fill(d, "Remarks", "QA-E2E-Unk-done")
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        return {"status": admin.get_doc("CRM Task", st["t1"]).data["status"]}

    def s5_second_unknown_then_add_contact():
        # Another Unknown task; this time the contact is added from the Add menu instead of Resolve.
        _new_sales_task(ctx, page, "Call", TOMORROW, co, "Unknown", "QA-E2E-Unk-2")
        t = _need(_task_by_remarks(ctx, admin, "QA-E2E-Unk-2"), "the second Unknown task")
        _ui_new_contact(ctx, page, "QA-E2E-Unk-Two", c2, co, mobile="9000000052")
        t = admin.get_doc("CRM Task", t["name"]).data
        return {"task_moved_to_new_contact": t["contact"] == c2, "task_still_unknown": t["contact"] == "unknown@nirmaan.app"}

    def s6_company_page():
        ui.goto(ctx, page, f"/companies/company?id={co}")
        page.get_by_role("tab", name=re.compile("^Contacts")).first.click()
        page.wait_for_timeout(1000)
        return {"lists_contact_one": page.get_by_text("QA-E2E-Unk-One").locator("visible=true").count() > 0,
                "lists_contact_two": page.get_by_text("QA-E2E-Unk-Two").locator("visible=true").count() > 0}

    return _run_journey([("1_company_without_contacts", s1_company_without_contacts),
                         ("2_task_with_unknown", s2_task_with_unknown),
                         ("3_resolve_by_new_contact", s3_resolve_by_new_contact), ("4_then_complete", s4_then_complete),
                         ("5_second_unknown_then_add_contact", s5_second_unknown_then_add_contact),
                         ("6_company_page", s6_company_page)], cleanup, pages=(page,))


# ---- J5 Home and Tasks agree: a task due today shows on Home, is updated from Home, then leaves the list
def ui_e2e_home_tasks(ctx, role, p):
    admin, page = ctx.client("admin"), ctx.page(role)
    remark, co, email = "QA-E2E-Home-Task", "QA-E2E-Home-Co", "qa-e2e-home@nirmaan.test"
    st = {}

    def cleanup():
        _delete_where(admin, "CRM Task", [["company", "=", co]])
        _delete_where(admin, "CRM Contacts", [["company", "=", co]])
        admin.delete("CRM Company", co)

    def home_row():
        return page.get_by_text(co).locator("visible=true").first.locator(
            "xpath=ancestor::*[.//button[normalize-space()='Update']][1]")

    def s1_schedule_for_today():
        _ui_new_company(ctx, page, co)
        _ui_new_contact(ctx, page, "QA-E2E-Home-Person", email, co, mobile="9000000061")
        _new_sales_task(ctx, page, "Call", TODAY, co, "QA-E2E-Home-Person", remark)
        t = _need(_task_by_remarks(ctx, admin, remark), "today's task")
        st["t"] = t["name"]
        return {"saved": True, "status": t["status"]}

    def s2_home_lists_it():
        ui.goto(ctx, page, "/")
        page.wait_for_timeout(1500)
        return {"home_shows_company_with_update": page.get_by_text(co).locator("visible=true").count() > 0
                and home_row().count() > 0}

    def s3_update_from_home():
        ui.goto(ctx, page, "/")
        page.wait_for_timeout(1500)
        home_row().get_by_role("button", name="Update").first.click()
        d = ui.dialog(page)
        _need(co in d.inner_text(), "the Update dialog for this journey's task")
        ui.choose(d, "Update Status To", "Completed")
        ui.fill(d, "Remarks", "QA-E2E-Home-done")
        ui.click(d, "Confirm")
        ui.dialog_closed(page)
        return {"status": admin.get_doc("CRM Task", st["t"]).data["status"]}

    def s4_lists_after_update():
        ui.goto(ctx, page, f"/tasks/task?id={st['t']}")
        page_actions = _visible_button(page, "Update Status")
        mine = {r["name"] for r in ctx.client(role).get_list(
            "CRM Task", fields=["name"], filters=[["status", "=", "Completed"], ["name", "=", st["t"]]]).data or []}
        return {"task_page_has_update": page_actions, "in_completed_list": st["t"] in mine}

    return _run_journey([("1_schedule_for_today", s1_schedule_for_today), ("2_home_lists_it", s2_home_lists_it),
                         ("3_update_from_home", s3_update_from_home), ("4_lists_after_update", s4_lists_after_update)],
                        cleanup, pages=(page,))


# ---- J6 Revision cycle: submitted -> client asks for changes -> resubmitted; Admin's Project Review follows
def ui_e2e_revision_cycle(ctx, role, p):
    admin, ps, pl, pa = ctx.client("admin"), ctx.page(role), ctx.page("est_lead"), ctx.page("admin")
    name, pkg = "QA-E2E-Rev", ctx.data["package"]

    def cleanup():
        _delete_where(admin, "CRM Task", [["boq", "=", name]])
        _delete_where(admin, "CRM Project Estimation", [["parent_project", "=", name]])
        admin.delete("CRM BOQ", name)

    def project():
        b = admin.get_doc("CRM BOQ", name).data
        return {"project_status": b["boq_status"], "project_value": str(b["boq_value"])}

    def in_review():
        ui.goto(ctx, pa, "/?homeTab=project_review")
        pa.wait_for_timeout(2000)
        return pa.get_by_text(name, exact=True).locator("visible=true").count() > 0

    def s1_create_and_review_tab():
        _ui_new_project(ctx, ps, name, ctx.data["companies"]["sales"], pkg)
        return {**project(), "in_admin_project_review": in_review()}

    def s2_first_submission():
        _ui_edit_row(ctx, pl, name, pkg, "BOQ", "BOQ Submitted", 100)
        return {**project(), "in_admin_project_review": in_review()}

    def s3_revision_requested():
        _ui_edit_row(ctx, pl, name, pkg, "BOQ", "Revision Pending")
        return {**project(), "row_status": _row(admin, name, pkg, "BOQ").get("status"),
                "in_admin_project_review": in_review()}

    def s4_revision_submitted():
        _ui_edit_row(ctx, pl, name, pkg, "BOQ", "Revision Submitted", 90, sub_status="WIP")
        return {**project(), "in_admin_project_review": in_review()}

    def s5_status_history():
        ui.goto(ctx, ps, f"/boqs/boq?id={name}")
        ps.wait_for_timeout(1500)
        sales_sees = ps.get_by_text("Project Status Update History").count() > 0
        ui.goto(ctx, pa, f"/boqs/boq?id={name}")
        pa.wait_for_timeout(1500)
        hist = pa.get_by_text("Project Status Update History").first.locator("xpath=..").inner_text()
        return {"sales_sees_history": sales_sees, "admin_history_shows_revision_pending": "Revision Pending" in hist,
                "admin_history_shows_revision_submitted": "Revision Submitted" in hist}

    return _run_journey([("1_create_and_review_tab", s1_create_and_review_tab), ("2_first_submission", s2_first_submission),
                         ("3_revision_requested", s3_revision_requested), ("4_revision_submitted", s4_revision_submitted),
                         ("5_status_history", s5_status_history)], cleanup, pages=(ps, pl, pa))


# ---- J7 Rename and search: Admin renames a company Sales is working; everything follows the new name
def ui_e2e_rename_search(ctx, role, p):
    admin, ps, pa = ctx.client("admin"), ctx.page(role), ctx.page("admin")
    old, new, proj = "QA-E2E-Ren-Old", "QA-E2E-Ren-New", "QA-E2E-Ren-BOQ"
    st = {}

    def cleanup():
        for co in (old, new):
            _delete_where(admin, "CRM Task", [["company", "=", co]])
            for b in admin.get_list("CRM BOQ", fields=["name"], filters=[["company", "=", co]]).data or []:
                _delete_where(admin, "CRM Project Estimation", [["parent_project", "=", b["name"]]])
                admin.delete("CRM BOQ", b["name"])
            _delete_where(admin, "CRM Contacts", [["company", "=", co]])
            admin.delete("CRM Company", co)

    def search(page, term):
        ui.goto(ctx, page, "/?homeTab=sales_review")
        box = page.get_by_placeholder("Search Something...")
        box.click()
        box.fill(term)
        page.wait_for_timeout(2500)
        found = page.get_by_text(term, exact=False).locator("visible=true").count() > 0
        page.keyboard.press("Escape")
        return found

    def s1_sales_builds_account():
        _ui_new_company(ctx, ps, old)
        _ui_new_project(ctx, ps, proj, old, ctx.data["package"])
        _new_sales_task(ctx, ps, "Call", TOMORROW, old, "Unknown", "QA-E2E-Ren-Task")
        t = _need(_task_by_remarks(ctx, admin, "QA-E2E-Ren-Task"), "the task")
        st["t"] = t["name"]
        return {"company": admin.get_doc("CRM Company", old).ok, "project": admin.get_doc("CRM BOQ", proj).ok, "task": True}

    def s2_search_finds_old_name():
        return {"found": search(ps, old)}

    def s3_admin_renames():
        ui.goto(ctx, pa, f"/companies/company?id={old}")
        pa.get_by_role("button", name="Rename BOQ").locator("visible=true").first.click()
        d = ui.dialog(pa)
        ui.fill(d, "New Document ID", new)
        ui.click(d, "Rename Company")
        pa.wait_for_timeout(2500)
        return {"old_gone": not admin.get_doc("CRM Company", old).ok, "new_exists": admin.get_doc("CRM Company", new).ok}

    def s4_links_follow():
        return {"project_company": admin.get_doc("CRM BOQ", proj).data.get("company"),
                "task_company": admin.get_doc("CRM Task", st["t"]).data.get("company")}

    def s5_sales_finds_new_name():
        found = search(ps, new)
        ui.goto(ctx, ps, f"/companies/company?id={new}")
        return {"search_finds_new": found, "company_page_lists_project": ps.get_by_text(proj).count() > 0}

    return _run_journey([("1_sales_builds_account", s1_sales_builds_account),
                         ("2_search_finds_old_name", s2_search_finds_old_name), ("3_admin_renames", s3_admin_renames),
                         ("4_links_follow", s4_links_follow), ("5_sales_finds_new_name", s5_sales_finds_new_name)],
                        cleanup, pages=(ps, pa))


# ---- J8 Deal follow-through: Sales marks a deal Hot and adds a remark; the counters on Home and company page move
def ui_e2e_deal_followup(ctx, role, p):
    admin, page, pl = ctx.client("admin"), ctx.page(role), ctx.page("est_lead")
    co, proj = "QA-E2E-Deal-Co", "QA-E2E-Deal-BOQ"
    st = {}

    def cleanup():
        _delete_where(admin, "CRM Note", [["title", "like", "QA-E2E-Deal%"]])
        _delete_where(admin, "CRM Task", [["company", "=", co]])
        _delete_where(admin, "CRM Project Estimation", [["parent_project", "=", proj]])
        admin.delete("CRM BOQ", proj)
        admin.delete("CRM Company", co)

    def s1_company_and_project():
        _ui_new_company(ctx, page, co)
        _ui_new_project(ctx, page, proj, co, ctx.data["package"])
        ui.goto(ctx, page, f"/companies/company?id={co}")
        st["co_hot"] = _stat(page, "Hot Deals")
        ui.goto(ctx, page, "/")
        st["home_hot"] = _stat(page, "Hot Deals")
        return {"project": admin.get_doc("CRM BOQ", proj).ok, "company_hot_deals": st["co_hot"]}

    def counters():
        ui.goto(ctx, page, f"/companies/company?id={co}")
        c = _stat(page, "Hot Deals")
        ui.goto(ctx, page, "/")
        return c, _stat(page, "Hot Deals")

    def s2_mark_hot():
        ui.goto(ctx, page, f"/boqs/boq?id={proj}")
        page.get_by_role("button", name="Update", exact=True).first.click()
        d = ui.dialog(page)
        ui.choose(d, "Deal Status", "Hot")
        ui.click(d, "Update Status")
        ui.dialog_closed(page)
        c, h = counters()
        # "Hot Deals" counts projects in Submitted / Negotiation, not deal status Hot
        return {"deal_status": admin.get_doc("CRM BOQ", proj).data.get("deal_status"),
                "company_hot_deals_changed": c != st["co_hot"], "home_hot_deals_changed": h != st["home_hot"]}

    def s3_add_remark():
        ui.goto(ctx, page, f"/boqs/boq?id={proj}")
        page.get_by_role("button", name="Add Remarks").first.click()
        d = ui.dialog(page)
        ui.fill(d, "Title", "QA-E2E-Deal-Remark")
        ui.fill(d, "Remark Content", "Client wants pricing by Friday")
        ui.click(d, "Add Remark")
        ui.dialog_closed(page)
        page.wait_for_timeout(1000)
        notes = admin.get_list("CRM Note", fields=["name"], filters=[["title", "=", "QA-E2E-Deal-Remark"]]).data or []
        return {"saved": len(notes) == 1, "shown_on_project": page.get_by_text("QA-E2E-Deal-Remark").count() > 0}

    def s4_lead_submits_then_counters_move():
        _ui_edit_row(ctx, pl, proj, ctx.data["package"], "BOQ", "BOQ Submitted", 50)
        co_hot, home_hot = counters()
        return {"company_before_after": [st["co_hot"], co_hot], "home_before_after": [st["home_hot"], home_hot],
                "company_hot_deals_up_by_1": co_hot is not None and st["co_hot"] is not None and co_hot - st["co_hot"] == 1,
                "home_hot_deals_up_by_1": home_hot is not None and st["home_hot"] is not None and home_hot - st["home_hot"] == 1}

    return _run_journey([("1_company_and_project", s1_company_and_project), ("2_mark_hot", s2_mark_hot),
                         ("3_add_remark", s3_add_remark), ("4_lead_submits_then_counters_move", s4_lead_submits_then_counters_move)],
                        cleanup, pages=(page, pl))


# ---- MRG-AUTH-005 Signing out of the CRM must not wipe Stack's saved browser data (one web address after the merge)
STACK_BROWSER_KEYS = {  # keys Stack keeps in the browser (frontend/src/zustand, settings); values are made up
    "nirmaan-approve-pr-drafts": '{"state":{"qa":"draft"},"version":0}',
    "nirmaan-boq-locks-disabled": "1",
}


def ui_mrg_logout_keeps_stack_storage(ctx, role, p):
    """Sign in through the form, put Stack's browser keys beside the CRM's, sign out of the CRM, and see which keys
    survive. The CRM's sign-out removes only its own keys (step 2.7)."""
    st, shots = {}, []

    def cleanup():
        if st.get("page"):
            try:
                st["page"].context.close()
            except Exception:  # noqa: BLE001
                pass
            st["page"] = None

    def s1_sign_in():
        st["page"] = page = _login_via_form(ctx, ctx.env.email(role), ctx.env.password)
        shots.append(page)
        return {"role_in_app": ctx.unfmt(_stored_role(page))}

    def s2_stack_keys_saved():
        page = st["page"]
        page.evaluate("keys => { for (const [k, v] of Object.entries(keys)) localStorage.setItem(k, v); }",
                      STACK_BROWSER_KEYS)
        return {"saved": all(page.evaluate("k => localStorage.getItem(k)", k) == v
                             for k, v in STACK_BROWSER_KEYS.items())}

    def s3_log_out():
        page = st["page"]
        ui.goto(ctx, page, "/")
        page.locator("header button, nav button").filter(has_text="Q").last.click()
        page.get_by_text("Log out", exact=True).click()
        page.wait_for_timeout(2500)
        return {"route": ctx.env.strip_app(page.url),
                "crm_role_cleared": page.evaluate("localStorage.getItem('role')") is None,
                "stack_keys_kept": all(page.evaluate("k => localStorage.getItem(k)", k) == v
                                       for k, v in STACK_BROWSER_KEYS.items())}

    return _run_journey([("1_sign_in", s1_sign_in), ("2_stack_keys_saved", s2_stack_keys_saved),
                         ("3_log_out", s3_log_out)], cleanup, pages=shots)


# ---- E2E-HOOK-* People records without the login hooks: a login is a CRM member only if the CRM added it,
# and removing a CRM record never removes the login (both matter once the CRM shares Stack's logins).
def _shows_text(page, text, timeout=3000):
    try:
        page.get_by_text(text, exact=True).locator("visible=true").first.wait_for(state="visible", timeout=timeout)
        return True
    except Exception:  # noqa: BLE001
        return False


def _close(st, *keys):
    for k in keys:
        if st.get(k):
            try:
                st[k].context.close()
            except Exception:  # noqa: BLE001
                pass
            st[k] = None


def ui_e2e_hook_back_office_login(ctx, role, p):
    """A login made in the back office (as Stack's Users screen will) signs in but is not a CRM member,
    is not on My Team, and can be given a User Permission (Stack's project assignment)."""
    from .flows import HOOK_EMAIL, _new_login, _people_rows, _remove_login, _need_ok
    admin, pa = ctx.client("admin"), ctx.page(role)
    table = ctx.env.names["people_table"]
    email, pw, name = HOOK_EMAIL.format("journey"), ctx.env.password + "x", "QA HookJourney"
    st, shots = {}, [pa]

    def cleanup():
        _close(st, "page")
        _remove_login(admin, email, table)

    def s1_back_office_login():
        _need_ok(_new_login(admin, email, "HookJourney"), "creating the login")
        _need_ok(admin.update("User", email, {"new_password": pw}), "setting the password")
        return {"login_created": True, "crm_record": bool(_people_rows(admin, table, email))}

    def s2_signs_in():
        st["page"] = page = _login_via_form(ctx, email, pw)
        shots.append(page)
        nav = [t.strip() for t in page.locator("nav a, aside a").locator("visible=true").all_inner_texts() if t.strip()]
        return {"lands_on": ctx.env.strip_app(page.url), "role_in_app": _stored_role(page) or "", "menu_items": nav}

    def s3_not_on_my_team():
        ui.goto(ctx, pa, "/team")
        return {"listed": _shows_text(pa, name)}

    def s4_project_assignment():
        r = admin.insert("User Permission", {"user": email, "allow": "CRM Company",
                                             "for_value": ctx.data["companies"]["sales"]})
        return {"saved": r.ok, "crm_record": bool(_people_rows(admin, table, email))}

    return _run_journey([("1_back_office_login", s1_back_office_login), ("2_signs_in", s2_signs_in),
                         ("3_not_on_my_team", s3_not_on_my_team), ("4_project_assignment", s4_project_assignment)],
                        cleanup, pages=shots)


def ui_e2e_hook_member_removed(ctx, role, p):
    """A member added by the CRM works; their CRM record is deleted in the back office; the login is kept and
    still signs in, now with no CRM role, and is gone from My Team."""
    from .flows import HOOK_EMAIL, _new_member, _people_rows, _remove_login, _need_ok
    admin, pa = ctx.client("admin"), ctx.page(role)
    table = ctx.env.names["people_table"]
    email, pw, name = HOOK_EMAIL.format("removed"), ctx.env.password + "x", "QA HookRemoved"
    st, shots = {}, [pa]

    def cleanup():
        _close(st, "page", "page2")
        _remove_login(admin, email, table)

    def s1_crm_adds_member():
        _need_ok(_new_member(ctx, admin, email, "HookRemoved", "9000000092"), "adding the member")
        _need_ok(admin.update("User", email, {"new_password": pw}), "setting the password")
        ui.goto(ctx, pa, "/team")
        return {"crm_record": bool(_people_rows(admin, table, email)), "listed": _shows_text(pa, name)}

    def s2_member_signs_in():
        st["page"] = page = _login_via_form(ctx, email, pw)
        shots.append(page)
        return {"lands_on": ctx.env.strip_app(page.url), "role_in_app": ctx.unfmt(_stored_role(page))}

    def s3_crm_record_deleted():
        _close(st, "page")
        rows = _people_rows(admin, table, email)
        d = admin.delete(table, _need(rows, "the CRM record")[0]["name"])
        login = admin.get_doc("User", email)
        return {"deleted": d.ok, "login_kept": login.ok, "login_enabled": bool(login.ok and login.data.get("enabled"))}

    def s4_signs_in_again():
        st["page2"] = page = _login_via_form(ctx, email, pw)
        shots.append(page)
        return {"lands_on": ctx.env.strip_app(page.url), "role_in_app": _stored_role(page) or ""}

    def s5_gone_from_my_team():
        ui.goto(ctx, pa, "/team")
        return {"listed": _shows_text(pa, name)}

    return _run_journey([("1_crm_adds_member", s1_crm_adds_member), ("2_member_signs_in", s2_member_signs_in),
                         ("3_crm_record_deleted", s3_crm_record_deleted), ("4_signs_in_again", s4_signs_in_again),
                         ("5_gone_from_my_team", s5_gone_from_my_team)], cleanup, pages=shots)


# ---- B1: the project page's status history, through the CRM's own check (cases/11_merge_fixes.yaml)
HISTORY_HEADING = "Project Status Update History"


def ui_fix_history_panel(ctx, role, p):
    """Open a project that has status history. Admin and Estimations see the history panel with its rows, read through
    nirmaan_crm.api.record_history (the page used to read Frappe's Version table, which only System Manager may read);
    Sales get no panel and the page asks for no history."""
    admin = ctx.client("admin")
    rows = admin.get_list("Version", fields=["docname"], limit=50, order_by="creation desc",
                          filters=[["ref_doctype", "=", "CRM BOQ"], ["data", "like", "%boq_status%"],
                                   ["docname", "not like", f"{ctx.env.prefix}%"]]).data or []
    # The newest history can belong to a project deleted since (QA data): take one that still exists.
    project = next((r["docname"] for r in rows if admin.get_doc("CRM BOQ", r["docname"]).ok), None)
    if not project:
        return "no project with history on this site"
    page = ctx.page(role)
    calls = []
    listener = lambda r: calls.append(r.status) if "record_history" in r.url else None  # noqa: E731
    page.on("response", listener)
    try:
        ui.goto(ctx, page, f"/boqs/boq?id={quote(project)}")
        page.wait_for_timeout(2500)
        panel = page.get_by_text(HISTORY_HEADING).locator("visible=true")
        shown = panel.count() > 0
        entries = 0
        if shown:
            panel.first.scroll_into_view_if_needed()
            entries = panel.first.locator("xpath=ancestor::div[2]").locator("tbody tr").count()
        return {"panel": shown, "has_entries": entries > 0,
                "history_calls": "none" if not calls else ("ok" if all(s == 200 for s in calls) else f"failed {calls}")}
    finally:
        page.remove_listener("response", listener)
