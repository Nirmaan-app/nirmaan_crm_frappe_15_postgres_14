"""Thin Frappe REST client: one logged-in requests.Session per QA user."""
import json
import re
from urllib.parse import quote

import requests

# ---------------------------------------------------------------- company merge (phase 2)
# After the company merge the CRM's companies live in Stack's Customers table: the ID is a CUST number and the
# CRM's name is the trading name (sales_reference_name). The cases still say "CRM Company" and name companies by
# their fixed QA names, so on a merged site (env names.company_doctype set) this client translates both ways:
# doctype and field going out, each QA company's name <-> its CUST ID in and out. Expected values are untouched.
OLD_COMPANY = "CRM Company"
COMPANY_IDS = {}  # QA company name -> CUST ID, shared by every client of one run


def _company_doctype(env):
    return (getattr(env, "names", None) or {}).get("company_doctype")


def _out(value, merged_dt=False):
    """A value going to the server: QA company names to CUST IDs (and company_name to the trading name field)."""
    if isinstance(value, str):
        return COMPANY_IDS.get(value, value)
    if isinstance(value, list):
        return [_out(v, merged_dt) for v in value]
    if isinstance(value, dict):
        return {("sales_reference_name" if merged_dt and k == "company_name" else k): _out(v, merged_dt)
                for k, v in value.items()}
    return value


def _in(value):
    """A value coming back: CUST IDs of QA companies to their QA names; a company's trading name also as company_name."""
    if not COMPANY_IDS:
        return value
    back = {v: k for k, v in COMPANY_IDS.items()}
    if isinstance(value, str):
        if value in back:
            return back[value]
        return re.sub(r"\bCUST-\d+\b", lambda m: back.get(m.group(0), m.group(0)), value)
    if isinstance(value, list):
        return [_in(v) for v in value]
    if isinstance(value, dict):
        out = {k: _in(v) for k, v in value.items()}
        if value.get("sales_reference_name"):
            out["company_name"] = value["sales_reference_name"]
        if value.get("doctype") == "Customers":
            out["doctype"] = OLD_COMPANY
        return out
    return value


class ApiResult:
    def __init__(self, resp):
        self.status = resp.status_code
        try:
            self.json = resp.json()
        except ValueError:
            self.json = None
        self.text = resp.text[:2000]
        if COMPANY_IDS and self.json is not None:
            self.json = _in(self.json)

    @property
    def ok(self):
        return 200 <= self.status < 300

    @property
    def data(self):
        j = self.json or {}
        return j.get("message", j.get("data"))

    @property
    def exc_type(self):
        j = self.json or {}
        return j.get("exc_type")

    def outcome(self):
        """Normalised outcome used as the observed value in many cases."""
        if self.ok:
            return "ok"
        if self.status == 403 or self.exc_type == "PermissionError":
            return "denied"
        if self.status == 404 or self.exc_type == "DoesNotExistError":
            return "not_found"
        if self.status == 417 or self.exc_type == "ValidationError":
            return "validation_error"
        return f"error_{self.status}"


class FrappeClient:
    def __init__(self, env, user_key=None):
        self.env = env
        self.base = env.base_url
        self.s = requests.Session()
        self.s.headers["Accept"] = "application/json"
        self.user_key = user_key
        self.email = None
        if user_key:
            self.login(env.email(user_key), env.password)

    def login(self, email, password):
        r = self.s.post(self.base + "/api/method/login", data={"usr": email, "pwd": password}, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"login failed for {email}: {r.status_code} {r.text[:200]}")
        self.email = email
        return r

    def cookies_for_browser(self):
        host = self.base.split("://", 1)[1].split(":")[0].split("/")[0]
        return [{"name": c.name, "value": c.value, "domain": host, "path": "/"} for c in self.s.cookies]

    # -- REST ----------------------------------------------------------
    def _dt(self, doctype):
        merged = _company_doctype(self.env)
        return merged if merged and doctype == OLD_COMPANY else doctype

    def _company_id(self, name):
        """A QA company's CUST ID; one made on a screen is looked up by its trading name."""
        if name in COMPANY_IDS or not isinstance(name, str) or name.startswith("CUST-"):
            return COMPANY_IDS.get(name, name)
        r = self.s.get(self._res_raw(_company_doctype(self.env)), timeout=30, params={
            "filters": json.dumps([["sales_reference_name", "=", name]]), "fields": json.dumps(["name"])})
        rows = (r.json() or {}).get("data") or [] if r.ok else []
        if rows:
            COMPANY_IDS[name] = rows[0]["name"]
        return COMPANY_IDS.get(name, name)

    def _res_raw(self, doctype, name=None):
        u = f"{self.base}/api/resource/{quote(doctype)}"
        return u + (f"/{quote(str(name), safe='')}" if name is not None else "")

    def _res(self, doctype, name=None):
        if _company_doctype(self.env) and doctype == OLD_COMPANY and name is not None:
            name = self._company_id(name)
        elif name is not None:
            name = _out(name)
        return self._res_raw(self._dt(doctype), name)

    def get_list(self, doctype, fields=None, filters=None, limit=0, order_by=None):
        if _company_doctype(self.env):
            merged_dt = doctype == OLD_COMPANY
            fields = [("sales_reference_name" if merged_dt and f == "company_name" else f) for f in (fields or ["name"])]
            filters = [[("sales_reference_name" if merged_dt and x == "company_name" else _out(x)) for x in f]
                       if isinstance(f, list) else f for f in (filters or [])] or None
        params = {"fields": json.dumps(fields or ["name"]), "limit_page_length": limit}
        if filters:
            params["filters"] = json.dumps(filters)
        if order_by:
            params["order_by"] = order_by
        return ApiResult(self.s.get(self._res(doctype), params=params, timeout=120))

    def get_doc(self, doctype, name):
        return ApiResult(self.s.get(self._res(doctype, name), timeout=30))

    def insert(self, doctype, doc):
        merged_dt = bool(_company_doctype(self.env)) and doctype == OLD_COMPANY
        body = _out(doc, merged_dt)
        if merged_dt and doc.get("company_name"):
            body.setdefault("legacy_crm_id", doc["company_name"])  # as the merge leaves a CRM company: old links open it
        resp = self.s.post(self._res(doctype), json=body, timeout=60)
        if merged_dt and resp.ok and doc.get("company_name"):
            COMPANY_IDS[doc["company_name"]] = resp.json()["data"]["name"]
        return ApiResult(resp)

    def update(self, doctype, name, values):
        merged_dt = bool(_company_doctype(self.env)) and doctype == OLD_COMPANY
        return ApiResult(self.s.put(self._res(doctype, name), json=_out(values, merged_dt), timeout=60))

    def delete(self, doctype, name):
        return ApiResult(self.s.delete(self._res(doctype, name), timeout=60))

    def call(self, method, http="POST", **kwargs):
        if _company_doctype(self.env):
            kwargs = {k: (_company_doctype(self.env) if v == OLD_COMPANY else v if k == "search_term" else _out(v))
                      for k, v in kwargs.items()}  # search text stays as typed
        payload = {k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in kwargs.items()}
        u = f"{self.base}/api/method/{method}"
        if http == "GET":
            r = self.s.get(u, params=payload, timeout=180)
        else:
            r = self.s.post(u, data=payload, timeout=180)
        return ApiResult(r)

    def logged_user(self):
        return self.call("frappe.auth.get_logged_user", http="GET").data
