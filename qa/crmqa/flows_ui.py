"""End-to-end feature flows driven through the browser, verified through the API.
Each flow: open the screen as `role`, do what a user does, then read the saved record
back as admin and report what was stored. All created records start with 'QA-' and are removed."""
import datetime as dt
import re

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
