"""Thin Frappe REST client: one logged-in requests.Session per QA user."""
import json
from urllib.parse import quote

import requests


class ApiResult:
    def __init__(self, resp):
        self.status = resp.status_code
        try:
            self.json = resp.json()
        except ValueError:
            self.json = None
        self.text = resp.text[:2000]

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
    def _res(self, doctype, name=None):
        u = f"{self.base}/api/resource/{quote(doctype)}"
        return u + (f"/{quote(str(name), safe='')}" if name is not None else "")

    def get_list(self, doctype, fields=None, filters=None, limit=0, order_by=None):
        params = {"fields": json.dumps(fields or ["name"]), "limit_page_length": limit}
        if filters:
            params["filters"] = json.dumps(filters)
        if order_by:
            params["order_by"] = order_by
        return ApiResult(self.s.get(self._res(doctype), params=params, timeout=120))

    def get_doc(self, doctype, name):
        return ApiResult(self.s.get(self._res(doctype, name), timeout=30))

    def insert(self, doctype, doc):
        return ApiResult(self.s.post(self._res(doctype), json=doc, timeout=60))

    def update(self, doctype, name, values):
        return ApiResult(self.s.put(self._res(doctype, name), json=values, timeout=60))

    def delete(self, doctype, name):
        return ApiResult(self.s.delete(self._res(doctype, name), timeout=60))

    def call(self, method, http="POST", **kwargs):
        payload = {k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in kwargs.items()}
        u = f"{self.base}/api/method/{method}"
        if http == "GET":
            r = self.s.get(u, params=payload, timeout=180)
        else:
            r = self.s.post(u, data=payload, timeout=180)
        return ApiResult(r)

    def logged_user(self):
        return self.call("frappe.auth.get_logged_user", http="GET").data
