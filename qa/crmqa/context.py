"""Shared run context: environment, logged-in API clients, browser pages, QA dataset,
placeholder formatting, and expected-vs-observed matching."""
import datetime as dt
import re

from .api import FrappeClient


class QAContext:
    def __init__(self, env):
        self.env = env
        self._clients = {}
        self._pages = {}
        self._pw = None
        self._browser = None
        self.data = {}
        self.current_role = None
        self.vars = {}

    # -------------------------------------------------------------- clients
    def client(self, user_key):
        if user_key not in self._clients:
            self._clients[user_key] = FrappeClient(self.env, user_key)
        return self._clients[user_key]

    # -------------------------------------------------------------- browser
    def _ensure_browser(self):
        if self._browser is None:
            from playwright.sync_api import sync_playwright
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=True)

    def page(self, user_key, fresh=False, mobile=False, warm=True):
        """A page logged in as user_key (None = logged out). Reused per user unless fresh.
        warm=True opens Home once and waits for the role to reach localStorage, because the
        route guard reads it synchronously (first render after login has no role yet)."""
        key = (user_key, mobile)
        if fresh or key not in self._pages:
            self._ensure_browser()
            vp = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}
            bctx = self._browser.new_context(viewport=vp)
            if user_key:
                bctx.add_cookies(self.client(user_key).cookies_for_browser())
            page = bctx.new_page()
            page.set_default_timeout(15000)
            if user_key and warm:
                page.goto(self.env.app_url("/"))
                try:
                    page.wait_for_function("localStorage.getItem('role') !== null", timeout=8000)
                except Exception:
                    pass  # a login with no CRM profile never gets a role
            if fresh:
                return page
            self._pages[key] = page
        return self._pages[key]

    def close(self):
        for p in self._pages.values():
            try:
                p.context.close()
            except Exception:
                pass
        if self._browser:
            self._browser.close()
            self._pw.stop()

    # ---------------------------------------------------------- placeholders
    def fmt(self, v):
        """Expand {email:sales} {profile:admin} {boq:sales} {company:sales2} {contact:sales}
        {task:est_user} {package} {today} {prefix} in strings (recursively in lists/dicts)."""
        if isinstance(v, list):
            return [self.fmt(x) for x in v]
        if isinstance(v, dict):
            return {k: self.fmt(x) for k, x in v.items()}
        if not isinstance(v, str):
            return v

        def rep(m):
            kind, _, arg = m.group(1).partition(":")
            if arg == "self":
                arg = self.current_role
            if kind == "email":
                return self.env.email(arg)
            if kind == "profile":
                return self.env.profile(arg) or ""
            if kind in ("boq", "company", "contact", "task"):
                return self.data[{"boq": "boqs", "company": "companies", "contact": "contacts",
                                  "task": "tasks"}[kind]][arg]
            if kind == "var":
                return str(self.vars[arg])
            if kind == "package":
                return self.data["package"]
            if kind == "today":
                return dt.date.today().isoformat()
            if kind == "days":
                return (dt.date.today() + dt.timedelta(days=int(arg))).isoformat()
            if kind == "month":
                return dt.date.today().strftime("%Y-%m")
            if kind in ("people_table", "people_role_field"):
                return self.env.names[kind]
            if kind == "prefix":
                return self.env.prefix
            return m.group(0)

        return re.sub(r"\{([a-z_]+(?::[A-Za-z_0-9]+)?)\}", rep, v)

    def fmt_dates(self, v):
        """Expand only date placeholders ({today}, {days:N}) - used on EXPECTED values."""
        if isinstance(v, list):
            return [self.fmt_dates(x) for x in v]
        if isinstance(v, dict):
            return {k: self.fmt_dates(x) for k, x in v.items()}
        if isinstance(v, str) and re.search(r"\{(today|days:-?\d+)\}", v):
            return self.fmt(v)
        return v

    def unfmt(self, v):
        """Reverse of fmt for observed values: site-specific emails / profile names become
        placeholders, so 'before' and 'after' observations compare equal."""
        if isinstance(v, list):
            return [self.unfmt(x) for x in v]
        if isinstance(v, dict):
            return {k: self.unfmt(x) for k, x in v.items()}
        if not isinstance(v, str):
            return v
        for key, u in self.env.users.items():
            if v == u["email"]:
                return "{email:%s}" % key
        for key, prof in self.env.roles.items():
            if v == prof:
                return "{profile:%s}" % key
        return v


# ------------------------------------------------------------------ matching
def matches(expected, observed):
    """'*' records only. dict = subset match. 'contains:'/'excludes:' for lists."""
    if expected == "*":
        return True
    if isinstance(expected, dict) and set(expected) == {"anyof"}:
        return any(matches(e, observed) for e in expected["anyof"])
    if isinstance(expected, dict) and isinstance(observed, dict):
        if set(expected) <= {"contains", "excludes"}:
            pass
        else:
            return all(k in observed and matches(v, observed[k]) for k, v in expected.items())
    if isinstance(expected, dict) and isinstance(observed, list):
        ok = all(x in observed for x in expected.get("contains", []))
        return ok and not any(x in observed for x in expected.get("excludes", []))
    if isinstance(expected, str) and expected.startswith("startswith:") and isinstance(observed, str):
        return observed.startswith(expected[len("startswith:"):])
    return expected == observed
