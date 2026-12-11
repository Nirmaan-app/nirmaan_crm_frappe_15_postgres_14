"""pytest wiring: one test per (case, role). Results go to results/<env>/<stamp>/results.json
and results.csv; tools/compare_runs.py diffs two such files.

    QA_ENV=before .venv/bin/pytest                 # whole catalogue
    QA_ENV=before .venv/bin/pytest -k RBAC          # one suite
    QA_ENV=before .venv/bin/pytest --type api      # API cases only (fast)
"""
import csv
import datetime as dt
import json
import os
import sys
import traceback
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from crmqa import data as qadata  # noqa: E402
from crmqa.catalogue import expected_for, load_cases  # noqa: E402
from crmqa.checks import CHECKS  # noqa: E402
from crmqa.config import QA_DIR, load_env  # noqa: E402
from crmqa.context import QAContext, matches  # noqa: E402

RESULTS = []


def pytest_addoption(parser):
    parser.addoption("--type", action="store", default=None, help="ui | api: run only that type")
    parser.addoption("--case", action="store", default=None, help="comma list of case-id prefixes")


def pytest_generate_tests(metafunc):
    if "case_role" not in metafunc.fixturenames:
        return
    only_type = metafunc.config.getoption("--type")
    only_case = metafunc.config.getoption("--case")
    params, ids = [], []
    for c in load_cases():
        if only_type and c["type"] != only_type:
            continue
        if only_case and not any(c["id"].startswith(x) for x in only_case.split(",")):
            continue
        for r in c["roles"]:
            params.append((c, r))
            ids.append(f"{c['id']}[{r}]")
    metafunc.parametrize("case_role", params, ids=ids)


@pytest.fixture(scope="session")
def ctx():
    env = load_env()
    c = QAContext(env)
    c.data = qadata.build(c.client("admin"), env)
    yield c
    if os.environ.get("QA_KEEP_DATA") != "1":
        qadata.reset(c.client("admin"), env)
    c.close()


def run_case(ctx, case, role):
    exp = ctx.fmt_dates(expected_for(case, role, ctx.env.label))
    rec = {"case_id": case["id"], "role": role, "suite": case["suite"], "area": case["area"],
           "feature": case["feature"], "type": case["type"], "priority": case["priority"],
           "merge": case["merge"], "title": case["title"], "expected": exp}
    ctx.current_role = role
    if case["check"] == "manual":
        rec.update(status="manual", observed=None)
        RESULTS.append(rec)
        return rec
    try:
        observed = CHECKS[case["check"]](ctx, None if role == "anon" else role, case.get("params", {}))
        observed = ctx.unfmt(observed)
        rec["observed"] = observed
        rec["status"] = "pass" if matches(exp, observed) else "fail"
    except Exception as e:  # noqa: BLE001
        rec["observed"] = None
        rec["status"] = "error"
        rec["error"] = f"{type(e).__name__}: {e}"
        rec["trace"] = traceback.format_exc()[-1500:]
    RESULTS.append(rec)
    return rec


def test_case(ctx, case_role):
    case, role = case_role
    rec = run_case(ctx, case, role)
    if rec["status"] == "manual":
        pytest.skip("manual case: run the steps by hand and record the result")
    if rec["status"] == "error":
        pytest.fail(rec["error"], pytrace=False)
    assert rec["status"] == "pass", f"expected {rec['expected']!r}, observed {rec['observed']!r}"


def pytest_sessionfinish(session, exitstatus):
    if not RESULTS:
        return
    env = load_env()
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = QA_DIR / "results" / env.label / stamp
    out.mkdir(parents=True, exist_ok=True)
    meta = {"env": env.label, "base_url": env.base_url, "started": stamp, "count": len(RESULTS),
            "summary": {s: sum(1 for r in RESULTS if r["status"] == s) for s in ("pass", "fail", "error", "manual")}}
    (out / "results.json").write_text(json.dumps({"meta": meta, "results": RESULTS}, indent=1, default=str))
    with open(out / "results.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "role", "status", "expected", "observed", "error", "title"])
        for r in RESULTS:
            w.writerow([r["case_id"], r["role"], r["status"], json.dumps(r["expected"]),
                        json.dumps(r.get("observed")), r.get("error", ""), r["title"]])
    latest = QA_DIR / "results" / env.label / "latest"
    if latest.is_symlink() or latest.exists():
        latest.unlink()
    latest.symlink_to(stamp)
    print(f"\n[crmqa] {meta['summary']} -> {out}")
