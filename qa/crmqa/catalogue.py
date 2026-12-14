"""Load and validate the test-case catalogue (cases/*.yaml) and user stories."""
from pathlib import Path

import yaml

from .config import QA_DIR

REQUIRED = ["id", "title", "area", "feature", "type", "priority", "roles", "steps", "expected", "check", "merge"]
AREAS = {"login", "role-access", "feature", "integration", "security", "data"}
MERGE = {"keep", "change", "review"}


def load_cases(paths=None):
    paths = paths or sorted((QA_DIR / "cases").glob("*.yaml"))
    cases, seen = [], set()
    for p in paths:
        doc = yaml.safe_load(Path(p).read_text())
        for c in doc["cases"]:
            c.setdefault("suite", doc["suite"])
            c["_file"] = Path(p).name
            missing = [k for k in REQUIRED if k not in c]
            if missing:
                raise ValueError(f"{c.get('id')} in {p}: missing {missing}")
            if c["id"] in seen:
                raise ValueError(f"duplicate case id {c['id']}")
            if c["area"] not in AREAS or c["merge"] not in MERGE:
                raise ValueError(f"{c['id']}: bad area/merge value")
            if c["merge"] == "change" and "after_expected" not in c:
                raise ValueError(f"{c['id']}: merge=change needs after_expected")
            seen.add(c["id"])
            cases.append(c)
    return cases


def expected_for(case, role, env_label):
    """Expected value for one role in this environment. Keys: role, 'all', or 'default'."""
    src = case["expected"]
    if env_label == "after" and case["merge"] == "change":
        src = case["after_expected"]
    if not isinstance(src, dict) or not (set(src) & (set(case["roles"]) | {"all", "default"})):
        return src
    if role in src:
        return src[role]
    return src.get("all", src.get("default"))


def load_stories():
    return yaml.safe_load((QA_DIR / "stories" / "user_stories.yaml").read_text())["stories"]
