#!/usr/bin/env python3
"""Compare a BEFORE run with an AFTER run, case by case and role by role.

    .venv/bin/python tools/compare_runs.py results/before/latest/results.json results/after/latest/results.json

Verdicts (one per case x role):
  OK               merge=keep and the after observation equals the before observation
  BROKEN           merge=keep but the observation changed, or the after run failed/errored
  CHANGED_AS_PLANNED  merge=change and the after run matches after_expected
  CHANGE_MISSING   merge=change but the after run still behaves like before
  CHANGE_WRONG     merge=change, behaviour changed, but not to after_expected
  REVIEW           merge=review and the observation changed (a person decides)
  SAME_REVIEW      merge=review and nothing changed
  NOT_RUN          present before, missing after
  NEW              present only after
  MANUAL           manual case - fill the result by hand
Writes compare.csv and compare.md next to the AFTER results file; exits 1 if anything is BROKEN.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path


def load(p):
    d = json.loads(Path(p).read_text())
    return d["meta"], {(r["case_id"], r["role"]): r for r in d["results"]}


def verdict(b, a):
    if a is None:
        return "NOT_RUN"
    if b is None:
        return "NEW"
    if a["status"] == "manual":
        return "MANUAL"
    same = json.dumps(b.get("observed"), sort_keys=True) == json.dumps(a.get("observed"), sort_keys=True)
    m = a["merge"]
    if m == "keep":
        return "OK" if same and a["status"] == "pass" else "BROKEN"
    if m == "change":
        # a["status"] was judged against after_expected when the AFTER run used env label "after"
        if same:
            return "OK" if a["status"] == "pass" else "CHANGE_MISSING"
        return "CHANGED_AS_PLANNED" if a["status"] == "pass" else "CHANGE_WRONG"
    return "SAME_REVIEW" if same else "REVIEW"


def main(before_path, after_path):
    bm, before = load(before_path)
    am, after = load(after_path)
    rows = []
    for key in sorted(set(before) | set(after)):
        b, a = before.get(key), after.get(key)
        ref = a or b
        rows.append({
            "verdict": verdict(b, a), "case_id": key[0], "role": key[1], "feature": ref["feature"],
            "area": ref["area"], "priority": ref["priority"], "merge": ref["merge"], "title": ref["title"],
            "before_status": b and b["status"], "after_status": a and a["status"],
            "before_observed": json.dumps(b and b.get("observed")), "after_observed": json.dumps(a and a.get("observed")),
            "after_expected": json.dumps(a and a.get("expected")), "after_error": (a or {}).get("error", ""),
        })
    out = Path(after_path).parent
    with open(out / "compare.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    counts = Counter(r["verdict"] for r in rows)
    order = ["BROKEN", "CHANGE_WRONG", "CHANGE_MISSING", "REVIEW", "NOT_RUN", "NEW", "MANUAL",
             "CHANGED_AS_PLANNED", "SAME_REVIEW", "OK"]
    md = [f"# CRM before/after comparison", "",
          f"Before: {bm['env']} {bm['started']} ({bm['base_url']})  ", f"After: {am['env']} {am['started']} ({am['base_url']})", "",
          "| Verdict | Count |", "|---|---|"] + [f"| {v} | {counts.get(v, 0)} |" for v in order if counts.get(v)]
    for v in order[:6]:
        sel = [r for r in rows if r["verdict"] == v]
        if not sel:
            continue
        md += ["", f"## {v}", "", "| Case | Role | Feature | Title | Before | After |", "|---|---|---|---|---|---|"]
        for r in sel:
            md.append(f"| {r['case_id']} | {r['role']} | {r['feature']} | {r['title']} | `{r['before_observed'][:80]}` | "
                      f"`{(r['after_observed'] if r['after_observed'] != 'null' else r['after_error'])[:80]}` |")
    (out / "compare.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:len(order) + 6]))
    print(f"\nwritten: {out/'compare.csv'}  {out/'compare.md'}")
    return 1 if counts.get("BROKEN") or counts.get("CHANGE_WRONG") else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
