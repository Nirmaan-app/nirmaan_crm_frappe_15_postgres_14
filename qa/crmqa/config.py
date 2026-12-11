"""Load an environment file (config/env.*.yaml) and expand ${VARS} from qa/.env / os.environ."""
import os
import re
from pathlib import Path

import yaml

QA_DIR = Path(__file__).resolve().parent.parent



def qa_password(cfg: dict) -> str:
    """The shared password of the qa logins. Never committed: QA_PASSWORD, else QA_PASSWORD=<pw> in qa/.env
    (git-ignored), else auth.password in the config (left empty in git)."""
    import os
    from pathlib import Path as _Path
    if os.environ.get("QA_PASSWORD"):
        return os.environ["QA_PASSWORD"]
    env_file = _Path(__file__).resolve().parents[1] / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.strip().startswith("QA_PASSWORD="):
                return line.split("=", 1)[1].strip().strip("'\"")
    pw = (cfg.get("auth") or {}).get("password")
    if pw:
        return pw
    raise RuntimeError("no qa password: set QA_PASSWORD or add QA_PASSWORD=<pw> to qa/.env")

def _load_dotenv():
    env = QA_DIR / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def _expand(obj):
    if isinstance(obj, str):
        return re.sub(r"\$\{(\w+)\}", lambda m: os.environ.get(m.group(1), m.group(0)), obj)
    if isinstance(obj, list):
        return [_expand(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _expand(v) for k, v in obj.items()}
    return obj


class Env:
    def __init__(self, path):
        _load_dotenv()
        self.path = Path(path)
        self.raw = _expand(yaml.safe_load(self.path.read_text()))
        r = self.raw
        self.label = r["label"]
        self.base_url = r["base_url"].rstrip("/")
        self.app_path = r["app_path"].rstrip("/")
        self.login_path = r["login_path"]
        self.roles = r["roles"]
        self.users = r["users"]
        self.names = r["names"]
        self.prefix = r.get("data_prefix", "QA-")
        self.password = qa_password(r)

    # -- helpers -------------------------------------------------------
    def user(self, key):
        return self.users[key]

    def email(self, key):
        return self.users[key]["email"]

    def profile(self, role_key):
        """Role profile name on this site for a logical role key (admin/sales/...) or a user key."""
        if role_key in self.users and role_key not in self.roles:
            role_key = self.users[role_key].get("role")
        return self.roles.get(role_key) if role_key else None

    def api(self, key):
        return self.names["api"][key]

    def app_url(self, route="/"):
        route = route if route.startswith("/") else "/" + route
        return f"{self.base_url}{self.app_path}{'' if route == '/' else route}"

    def strip_app(self, url):
        """Turn a full URL into an app-relative route ('/crm/boqs?x' -> '/boqs')."""
        path = re.sub(r"^https?://[^/]+", "", url).split("?")[0].split("#")[0]
        if path.startswith(self.app_path):
            path = path[len(self.app_path):]
        return path.rstrip("/") or "/"


def load_env(name_or_path=None):
    name_or_path = name_or_path or os.environ.get("QA_ENV", "before")
    p = Path(name_or_path)
    if not p.suffix:
        p = QA_DIR / "config" / f"env.{name_or_path}.yaml"
    return Env(p)
