"""Check implementations. Each check takes (ctx, role, params) and returns an OBSERVED value
(plain JSON). The runner compares it with the case's expected value for that role and
records both, so 'before' and 'after' runs can be diffed observation by observation.

ctx gives: ctx.env, ctx.client(user_key), ctx.page(user_key|None), ctx.data (QA dataset names),
ctx.fmt(str) for {placeholders}.
"""
import re

CHECKS = {}


def check(name):
    def deco(fn):
        CHECKS[name] = fn
        return fn
    return deco


# ------------------------------------------------------------------ UI checks
def _settle(page, ms=1500):
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(ms)


def _goto(ctx, page, route):
    page.goto(ctx.env.app_url(ctx.fmt(route)))
    _settle(page)


@check("ui_route")
def ui_route(ctx, role, p):
    """Open a route; observed = 'allowed' if we stay on it, else 'redirect:<route>'."""
    page = ctx.page(role, fresh=p.get("cold", False), warm=not p.get("cold", False))
    target = ctx.fmt(p["path"])
    _goto(ctx, page, target)
    final = ctx.env.strip_app(page.url)
    want = target.split("?")[0].rstrip("/") or "/"
    return "allowed" if final == want else f"redirect:{final}"


@check("ui_nav")
def ui_nav(ctx, role, p):
    """Labels of the left sidebar (desktop) in order."""
    page = ctx.page(role)
    _goto(ctx, page, p.get("path", "/"))
    page.wait_for_timeout(p.get("wait_ms", 2500))  # nav retries role lookup for up to 5 s
    labels = []
    for a in page.locator("aside a").all():
        t = a.inner_text().strip()
        if t and t != "CRM":
            labels.append(t)
    return labels


@check("ui_tabs")
def ui_tabs(ctx, role, p):
    page = ctx.page(role)
    _goto(ctx, page, p.get("path", "/"))
    return [t.inner_text().strip() for t in page.get_by_role("tab").all()]


@check("ui_texts")
def ui_texts(ctx, role, p):
    """{text: visible?} for each text, on the given route."""
    page = ctx.page(role)
    _goto(ctx, page, p["path"])
    if p.get("click"):
        page.get_by_text(p["click"], exact=True).first.click()
        _settle(page, 800)
    out = {}
    for t in p["texts"]:
        loc = page.get_by_text(t, exact=p.get("exact", True))
        try:
            loc.first.wait_for(state="visible", timeout=p.get("timeout_ms", 2500))
            out[t] = True
        except Exception:
            out[t] = False
    return out


@check("ui_buttons")
def ui_buttons(ctx, role, p):
    """{button name: visible?} using accessible role=button lookups."""
    page = ctx.page(role)
    _goto(ctx, page, p["path"])
    out = {}
    for name in p["buttons"]:
        loc = page.get_by_role("button", name=name, exact=p.get("exact", False))
        try:
            loc.first.wait_for(state="visible", timeout=p.get("timeout_ms", 2500))
            out[name] = True
        except Exception:
            out[name] = False
    return out


FAB_SELECTOR = "button[aria-label='Open menu']"


@check("ui_fab")
def ui_fab(ctx, role, p):
    """Open the floating + button and list its options (empty list = no FAB)."""
    page = ctx.page(role)
    _goto(ctx, page, p["path"])
    fab = page.locator(ctx.env.raw.get("selectors", {}).get("fab", FAB_SELECTOR)).last
    try:
        fab.wait_for(state="visible", timeout=3000)
    except Exception:
        return []
    pat = re.compile(r"^Add (New|Follow-up) ")
    before = {t.strip() for t in page.get_by_text(pat).locator("visible=true").all_inner_texts()}
    fab.click(force=True)
    page.wait_for_timeout(700)
    after = [t.strip() for t in page.get_by_text(pat).locator("visible=true").all_inner_texts()]
    # an option that is also a page button appears twice once the menu is open
    labels = {t for t in after if t not in before or after.count(t) > 1}
    try:
        page.locator("button[aria-label='Close menu'], #overlay").first.click(timeout=3000)
    except Exception:
        page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    return sorted(labels)


@check("ui_open_dialog")
def ui_open_dialog(ctx, role, p):
    """Click a trigger (button text) and report the dialog title + which field labels exist."""
    page = ctx.page(role)
    _goto(ctx, page, p["path"])
    if p.get("via_fab"):
        page.locator(ctx.env.raw.get("selectors", {}).get("fab", FAB_SELECTOR)).last.click()
        page.wait_for_timeout(500)
    page.get_by_text(p["trigger"], exact=True).locator("visible=true").last.click()
    dlg = page.get_by_role("dialog")
    try:
        dlg.first.wait_for(state="visible", timeout=4000)
    except Exception:
        return {"dialog": None}
    then = p.get("then_click")
    if isinstance(then, dict):
        then = then.get(role)
    if then:
        dlg.get_by_text(then, exact=True).first.click()
        page.wait_for_timeout(800)
        dlg = page.get_by_role("dialog")
    title = dlg.last.get_by_role("heading").first.inner_text().strip() if dlg.last.get_by_role("heading").count() else None
    out = {"dialog": title}
    for f in p.get("fields", []):
        out[f] = dlg.last.get_by_text(f, exact=False).count() > 0
    page.keyboard.press("Escape")
    return out


@check("ui_logged_out")
def ui_logged_out(ctx, role, p):
    page = ctx.page(None)
    _goto(ctx, page, p["path"])
    return f"redirect:{ctx.env.strip_app(page.url)}"


@check("ui_login_form")
def ui_login_form(ctx, role, p):
    """Log in through the real form. role=None + p.bad_password tests the error path."""
    form = {"email_placeholder": "you@company.com", "password_placeholder": "Enter your password",
            "submit": "Sign in"}
    form.update(ctx.env.raw.get("login_form", {}))  # the merged site may use Stack's login page
    page = ctx.page(None, fresh=True)
    page.goto(ctx.env.base_url + ctx.env.login_path)
    _settle(page, 500)
    email = ctx.env.email(p.get("user", role))
    page.get_by_placeholder(form["email_placeholder"]).fill(email)
    page.get_by_placeholder(form["password_placeholder"]).fill(
        "wrong-password" if p.get("bad_password") else ctx.env.password)
    page.get_by_role("button", name=form["submit"]).click()
    page.wait_for_timeout(3000)
    _settle(page, 500)
    if p.get("bad_password"):
        err = page.get_by_text(re.compile("Invalid|Incorrect|credentials", re.I))
        return {"route": ctx.env.strip_app(page.url), "error_shown": err.count() > 0}
    return {"route": ctx.env.strip_app(page.url),
            "role_in_storage": page.evaluate("localStorage.getItem('role')") is not None}


# ----------------------------------------------------------------- API checks
@check("api_list_scope")
def api_list_scope(ctx, role, p):
    """Which of the named QA records a role can see in a LIST query.
    params: doctype, title_field, records {label: name-or-title}. observed {label: bool} or outcome."""
    c = ctx.client(role)
    field = p.get("title_field", "name")
    r = c.get_list(p["doctype"], fields=["name", field], filters=[[field, "like", f"{ctx.env.prefix}%"]])
    if not r.ok:
        return r.outcome()
    seen = {row[field] for row in (r.data or [])} | {row["name"] for row in (r.data or [])}
    return {label: ctx.fmt(v) in seen for label, v in p["records"].items()}


@check("api_get")
def api_get(ctx, role, p):
    r = ctx.client(role).get_doc(p["doctype"], ctx.fmt(p["name"]))
    return r.outcome()


@check("api_update")
def api_update(ctx, role, p):
    """PUT values (then restore originals as admin). observed = outcome."""
    dt, name = p["doctype"], ctx.fmt(p["name"])
    values = {k: ctx.fmt(v) for k, v in p["values"].items()}
    admin = ctx.client("admin")
    before = admin.get_doc(dt, name).data or {}
    r = ctx.client(role).update(dt, name, values)
    if r.ok and p.get("restore", True):
        admin.update(dt, name, {k: before.get(k) for k in values})
    return r.outcome()


@check("api_insert")
def api_insert(ctx, role, p):
    """Insert a doc; observed = outcome (+ selected fields of the saved doc). Deleted afterwards."""
    dt = p["doctype"]
    doc = {k: ctx.fmt(v) for k, v in p["doc"].items()}
    r = ctx.client(role).insert(dt, doc)
    out = {"outcome": r.outcome()}
    if r.ok:
        for f in p.get("observe", []):
            v = r.data.get(f)
            out[f] = ctx.unfmt(v)
        if p.get("cleanup", True):
            ctx.client("admin").delete(dt, r.data["name"])
    return out if p.get("observe") else out["outcome"]


@check("api_delete_other")
def api_delete_other(ctx, role, p):
    """Can this role delete a record? Uses a throw-away copy made by admin."""
    dt = ctx.fmt(p["doctype"])
    doc = {k: ctx.fmt(v) for k, v in p["doc"].items()}
    admin = ctx.client("admin")
    made = admin.insert(dt, doc)
    if not made.ok:
        return f"setup_failed:{made.outcome()}"
    r = ctx.client(role).delete(dt, made.data["name"])
    if not r.ok:
        admin.delete(dt, made.data["name"])
    return r.outcome()


@check("api_call")
def api_call(ctx, role, p):
    """Call a whitelisted method (p.method is a key in env.names.api or a dotted path)."""
    method = ctx.env.names["api"].get(p["method"], p["method"])
    args = {k: ctx.fmt(v) for k, v in (p.get("args") or {}).items()}
    r = ctx.client(role).call(method, http=p.get("http", "POST"), **args)
    if not p.get("observe"):
        return r.outcome()
    out = {"outcome": r.outcome()}
    if r.ok:
        for name, expr in p["observe"].items():
            out[name] = OBSERVERS[expr](ctx, role, r.data)
    return out


# Small named extractors used by api_call 'observe' (keeps YAML declarative).
def _doctypes(ctx, role, data):
    return sorted({x["doctype"] for x in (data or [])})


def _names(ctx, role, data):
    return sorted({ctx.unfmt(x["name"]) for x in (data or []) if str(x.get("name", "")).startswith(ctx.env.prefix)
                   or "@nirmaan.test" in str(x.get("name", ""))})


def _has_other_sales(ctx, role, data):
    """Report payloads: do they include QA-BOQ-Sales2 (sales2's project)?"""
    blob = str(data)
    return "QA-BOQ-Sales2" in blob


def _count_type(ctx, role, data):
    return type(data).__name__


def _salespersons(ctx, role, data):
    sp = (data or {}).get("salespersons") if isinstance(data, dict) else None
    return "all" if sp in (None, [], ["__all__"]) else sorted(ctx.unfmt(x) for x in sp)


def _keys(ctx, role, data):
    return sorted(data.keys()) if isinstance(data, dict) else type(data).__name__


def _len_bucket(ctx, role, data):
    n = len(data or [])
    return "0" if n == 0 else ("1-9" if n < 10 else "10+")


OBSERVERS = {"doctypes": _doctypes, "qa_names": _names, "has_other_sales": _has_other_sales,
             "type": _count_type, "salespersons": _salespersons, "keys": _keys, "len_bucket": _len_bucket}


@check("flow")
def flow(ctx, role, p):
    from . import flows, flows_ui
    fn = getattr(flows, p["name"], None) or getattr(flows_ui, p["name"])
    return fn(ctx, role, p)


# ------------------------------------------------------------- declarative form rules
def _apply_setup(ctx, setup):
    """setup items: {update: doctype, name, values} (restored afterwards) or
    {create: doctype, doc, as: var} (deleted afterwards). Run as admin."""
    admin, undo = ctx.client("admin"), []
    for s in setup or []:
        if "update" in s:
            name = ctx.fmt(s["name"])
            vals = {k: ctx.fmt(v) for k, v in s["values"].items()}
            old = admin.get_doc(s["update"], name).data or {}
            r = admin.update(s["update"], name, vals)
            if not r.ok:
                raise RuntimeError(f"setup update failed: {r.text[:300]}")
            restore = {k: old.get(k) for k in vals}
            if "cascade_deadline" in vals:
                restore["cascade_deadline"] = 1  # put child rows back too
            undo.append(("update", s["update"], name, restore))
        else:
            doc = {k: ctx.fmt(v) for k, v in s["doc"].items()}
            r = admin.insert(s["create"], doc)
            if not r.ok:
                raise RuntimeError(f"setup create failed: {r.text[:300]}")
            ctx.vars[s["as"]] = r.data["name"]
            undo.append(("delete", s["create"], r.data["name"], None))
    return undo


def _undo(ctx, undo):
    admin = ctx.client("admin")
    for kind, dt, name, vals in reversed(undo):
        if kind == "update":
            admin.update(dt, name, vals)
        else:
            admin.delete(dt, name)


def _open(ctx, page, o):
    from . import ui
    ui.goto(ctx, page, o["path"])
    if o.get("fab"):
        ui.open_fab(page, o["fab"])
    elif o.get("button"):
        page.get_by_role("button", name=o["button"], exact=True).locator("visible=true").first.click()
    elif o.get("row_pencil"):
        page.locator("tr").filter(has_text=ctx.fmt(o["row_pencil"])).first.locator("button").last.click()
    if o.get("then_button"):
        ui.dialog(page).get_by_role("button", name=o["then_button"], exact=True).click()
        page.wait_for_timeout(600)


def _options(d, label):
    from . import ui
    box = ui._field(d, label)
    if box.locator("select").count() and not box.locator("input[role=combobox]").count():
        return [o.strip() for o in box.locator("select option").all_inner_texts() if o.strip()]
    inp = box.locator("input[role=combobox]").first
    inp.click(force=True)
    d.page.wait_for_timeout(700)
    opts = [o.strip() for o in d.page.locator("[id*='-option-']").all_inner_texts()]
    inp.press("Tab")
    d.page.wait_for_timeout(200)
    return opts


@check("ui_form")
def ui_form(ctx, role, p):
    """Open a dialog in a given record state, act, optionally submit, and observe.
    params: setup, open{path, fab|button|row_pencil, then_button}, actions [[op, label, value]],
    submit, observe{title, fields, options, errors, texts, toast, dialog_open, record{doctype,name,fields}}"""
    from . import ui
    undo = _apply_setup(ctx, p.get("setup"))
    page = ctx.page(role)
    out = {}
    try:
        _open(ctx, page, p["open"])
        ui.settle(page, 800)  # dialogs load their own data (e.g. estimation rows decide field labels)
        d = ui.dialog(page) if p.get("dialog", True) else None
        if p.get("dialog", True) is False:
            page.wait_for_timeout(1200)
        obs = p.get("observe", {})
        if d is not None and obs.get("title"):
            h = d.get_by_role("heading")
            out["title"] = h.first.inner_text().strip() if h.count() else None
        for op, label, *val in p.get("actions", []):
            v = ctx.fmt(val[0]) if val else None
            if op == "fill":
                ui.fill(d, label, v)
            elif op == "choose":
                ui.choose(d, label, v)
            elif op == "check":
                ui.check(d, label)
            elif op == "click":  # page-wide: confirmations are alertdialogs layered over the form
                page.get_by_role("button", name=label, exact=True).locator("visible=true").last.click()
                page.wait_for_timeout(700)
                d = ui.dialog(page) if page.get_by_role("dialog").count() else d
            elif op == "type":
                inp = ui._field(d, label).locator("input:not([role=combobox]), textarea").first
                inp.click()
                inp.press_sequentially(v, delay=40)
            elif op == "clear":
                ui._field(d, label).locator("input:not([role=combobox]), textarea").first.fill("")
        for label in obs.get("options", []):
            out[f"options:{label}"] = _options(d, label)
        if p.get("submit"):
            d.get_by_role("button", name=p["submit"], exact=True).last.click()
            page.wait_for_timeout(p.get("wait_ms", 1500))
        for label in obs.get("fields", []):
            scope = page.get_by_role("dialog").last if page.get_by_role("dialog").count() else page
            out[f"field:{label}"] = scope.locator("label").filter(
                has_text=re.compile(r"^\s*" + re.escape(label) + r"\s*\*?\s*$")).locator("visible=true").count() > 0
        for b in obs.get("buttons", []):
            out[f"button:{b}"] = page.get_by_role("button", name=b, exact=True).locator("visible=true").count() > 0
        for label in obs.get("values", []):
            box = ui._field(page.get_by_role("dialog").last, label)
            out[f"value:{label}"] = box.locator("input:not([role=combobox]), textarea, select").first.input_value()
        for t in obs.get("texts", []) + obs.get("errors", []):
            out[t] = page.get_by_text(ctx.fmt(t), exact=False).locator("visible=true").count() > 0
        if "dialog_open" in obs:
            out["dialog_open"] = page.get_by_role("dialog").locator("visible=true").count() > 0
        if obs.get("dialog_title_after"):
            dl = page.get_by_role("dialog").locator("visible=true")
            out["dialog_title_after"] = dl.last.get_by_role("heading").first.inner_text().strip() if dl.count() else None
        rec = obs.get("record")
        if rec:
            doc = ctx.client("admin").get_doc(rec["doctype"], ctx.fmt(rec["name"])).data or {}
            for f in rec["fields"]:
                out[f"saved:{f}"] = ctx.unfmt(doc.get(f))
        if obs.get("api"):
            from . import flows
            out.update(getattr(flows, obs["api"])(ctx, role, p))
    finally:
        if page.get_by_role("dialog").count():
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)
        _undo(ctx, undo)
    return out
