#!/usr/bin/env python3
"""Draw how features, user stories and test cases connect, as one HTML page.

    .venv/bin/python tools/feature_map.py [results/before/latest/results.json]
                                          [--after results/after/latest/results.json]
                                          [--out feature_map.html]

Features come from each case's `feature` field ("A + B" counts for both A and B). A story belongs
to every feature its linked cases cover. Results (pass/fail per role) and story fit come from the
results file; without one the map still shows the links, with every case "not run".
Writes feature_map.html next to the results file unless --out is given.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

QA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QA))
sys.path.insert(0, str(QA / "tools"))
from crmqa.catalogue import load_cases, load_stories  # noqa: E402
from story_fit import fit_rows  # noqa: E402


def story_groups():
    """Section headings in user_stories.yaml ("# ---- companies") for each story id."""
    group, out = "other", {}
    for line in (QA / "stories" / "user_stories.yaml").read_text().splitlines():
        m = re.match(r"#\s*-{5,}\s*(.+)$", line)
        if m:
            group = m.group(1).strip()
        m = re.match(r"-\s+id:\s*(\S+)", line)
        if m:
            out[m.group(1)] = group
    return out


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(QA.resolve()))
    except ValueError:
        return str(path)


def case_status(runs):
    if not runs:
        return "not_run"
    st = {r["status"] for r in runs}
    if st & {"fail", "error"}:
        return "fail"
    if st == {"manual"}:
        return "manual"
    return "pass"


def load_results(path):
    if not path or not Path(path).exists():
        return None, {}
    data = json.loads(Path(path).read_text())
    by_case = {}
    for r in data["results"]:
        by_case.setdefault(r["case_id"], []).append(r)
    return data, by_case


def build(results_path, after_path):
    cases = load_cases()
    stories = load_stories()
    groups = story_groups()
    data, by_case = load_results(results_path)
    _, after_by_case = load_results(after_path)

    links = {s["id"]: set(s["cases"]) for s in stories}
    for c in cases:
        for sid in c.get("stories", []):
            links.setdefault(sid, set()).add(c["id"])
    case_stories = {}
    for sid, cids in links.items():
        for cid in cids:
            case_stories.setdefault(cid, set()).add(sid)

    fit = {r["story"]: r for r in fit_rows(data)} if data else {}

    def runs_view(runs):
        return [{"role": r["role"], "status": r["status"], "expected": r.get("expected"),
                 "observed": r.get("observed")} for r in runs]

    out_cases = []
    for c in cases:
        feats = list(dict.fromkeys(f.strip() for f in c["feature"].split("+") if f.strip()))
        runs = by_case.get(c["id"], [])
        after = after_by_case.get(c["id"], [])
        out_cases.append({
            "id": c["id"], "title": c["title"], "features": feats, "area": c["area"], "type": c["type"],
            "priority": c["priority"], "check": c["check"], "merge": c["merge"], "roles": c["roles"],
            "file": c["_file"], "steps": c.get("steps", []), "notes": c.get("notes", ""),
            "stories": sorted(case_stories.get(c["id"], [])),
            "status": case_status(runs), "runs": runs_view(runs),
            "after_status": case_status(after) if after_path else None, "after_runs": runs_view(after),
        })
    case_by_id = {c["id"]: c for c in out_cases}

    out_stories = []
    for s in stories:
        cids = sorted(links.get(s["id"], []))
        feats = sorted({f for cid in cids for f in case_by_id[cid]["features"]})
        f = fit.get(s["id"], {})
        out_stories.append({
            "id": s["id"], "role": s["role"], "story": s["story"], "acceptance": s.get("acceptance", []),
            "gaps": s.get("gaps") or {}, "merge_note": s.get("merge_note", ""), "group": groups.get(s["id"], "other"),
            "cases": cids, "features": feats, "fit": f.get("fit", "not_run"),
            "missing": [cid for cid in s["cases"] if cid not in case_by_id],
        })

    features = {}
    for c in out_cases:
        for f in c["features"]:
            features.setdefault(f, {"name": f, "cases": [], "stories": set()})["cases"].append(c["id"])
            features[f]["stories"].update(c["stories"])
    out_features = sorted(({"name": f["name"], "cases": f["cases"], "stories": sorted(f["stories"])}
                           for f in features.values()), key=lambda f: -len(f["cases"]))

    meta = {"run": data["meta"]["started"] if data else None, "env": data["meta"]["env"] if data else None,
            "summary": data["meta"].get("summary") if data else None,
            "results_file": rel(results_path) if data else None, "after": bool(after_path)}
    return {"meta": meta, "features": out_features, "stories": out_stories, "cases": out_cases}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("results", nargs="?", default=str(QA / "results/before/latest/results.json"))
    ap.add_argument("--after")
    ap.add_argument("--out")
    a = ap.parse_args()
    res = Path(a.results)
    payload = build(res, a.after)
    out = Path(a.out) if a.out else (res.parent / "feature_map.html" if res.exists() else QA / "feature_map.html")
    page = (QA / "tools" / "feature_map.template.html").read_text()
    blob = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    title = f"CRM feature map · {payload['meta']['env'] or 'no run'} {payload['meta']['run'] or ''}".strip()
    out.write_text(page.replace("__DATA__", blob).replace("__TITLE__", html.escape(title)))
    print(f"{len(payload['features'])} features, {len(payload['stories'])} stories, {len(payload['cases'])} cases")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
