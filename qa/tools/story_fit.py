#!/usr/bin/env python3
"""Check whether each user story fits the behaviour seen in a run.

    .venv/bin/python tools/story_fit.py results/before/latest/results.json

fits            every linked automated case passed for every role, and no known gap
fits_with_gaps  automated cases passed, but the story lists a gap case that contradicts it
                (a gap is "closed" when that case ran with merge=change and passed after_expected)
broken          a linked automated case failed or errored in this run
manual_only     only manual cases are linked
Writes story_fit.csv / story_fit.md next to the results file.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from crmqa.catalogue import load_cases, load_stories  # noqa: E402


def fit_rows(data):
    """One row per story with its fit for this run (data = a parsed results.json)."""
    env = data["meta"]["env"]
    by_case = {}
    for r in data["results"]:
        by_case.setdefault(r["case_id"], []).append(r)
    cases = {c["id"]: c for c in load_cases()}
    rows = []
    linked = {}
    for c in cases.values():
        for sid in c.get("stories", []):
            linked.setdefault(sid, set()).add(c["id"])
    for s in load_stories():
        s["cases"] = sorted(set(s["cases"]) | linked.get(s["id"], set()))
        runs = [r for cid in s["cases"] for r in by_case.get(cid, [])]
        auto = [r for r in runs if r["status"] != "manual"]
        bad = sorted({f"{r['case_id']}[{r['role']}]" for r in auto if r["status"] in ("fail", "error")})
        open_gaps = []
        for gid, why in (s.get("gaps") or {}).items():
            g = cases.get(gid)
            closed = env == "after" and g and g["merge"] == "change" and all(
                r["status"] == "pass" for r in by_case.get(gid, [])) and by_case.get(gid)
            if not closed:
                open_gaps.append(f"{gid}: {why}")
        if bad:
            fit = "broken"
        elif not auto:
            fit = "manual_only"
        elif open_gaps:
            fit = "fits_with_gaps"
        else:
            fit = "fits"
        not_run = [c for c in s["cases"] if c not in by_case]
        rows.append({"story": s["id"], "role": s["role"], "fit": fit, "story_text": s["story"],
                     "automated_runs": len(auto), "passed": sum(r["status"] == "pass" for r in auto),
                     "failing": "; ".join(bad), "open_gaps": " | ".join(open_gaps),
                     "cases_not_in_run": ", ".join(not_run), "merge_note": s.get("merge_note", "")})
    return rows


def main(results_path):
    data = json.loads(Path(results_path).read_text())
    env = data["meta"]["env"]
    rows = fit_rows(data)
    out = Path(results_path).parent
    with open(out / "story_fit.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    md = [f"# Story fit ({env} run {data['meta']['started']})", "",
          "| Story | Fit | Passed | Failing | Open gaps |", "|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['story']} | {r['fit']} | {r['passed']}/{r['automated_runs']} | {r['failing']} | {r['open_gaps']} |")
    (out / "story_fit.md").write_text("\n".join(md) + "\n")
    from collections import Counter
    print(Counter(r["fit"] for r in rows))
    print(f"written: {out/'story_fit.csv'}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
