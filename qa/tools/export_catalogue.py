#!/usr/bin/env python3
"""Export the catalogue to one Excel workbook that testers and reviewers can fill in.

    .venv/bin/python tools/export_catalogue.py [--before results/before/latest/results.json]
                                               [--after results/after/latest/results.json]
                                               [--out CRM_Test_Catalogue.xlsx]

Sheets: How to use | Test cases (one row per case x role, with before/after result columns) |
Role matrix | User stories (with fit) | Known gaps
"""
import argparse
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

QA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QA))
from crmqa.catalogue import expected_for, load_cases, load_stories  # noqa: E402

HEAD = PatternFill("solid", fgColor="1F2937")
PASS = PatternFill("solid", fgColor="DCFCE7")
FAIL = PatternFill("solid", fgColor="FEE2E2")
MAN = PatternFill("solid", fgColor="FEF9C3")
ROLE_NAMES = {"admin": "Admin", "sales": "Sales", "sales2": "Sales (2nd user)", "est_user": "Estimations User",
              "est_lead": "Estimations Lead", "norole": "No CRM role", "blankrole": "Sales, empty CRM role field",
              "anon": "Logged out"}


def results(path):
    if not path or not Path(path).exists():
        return {}
    d = json.loads(Path(path).read_text())
    return {(r["case_id"], r["role"]): r for r in d["results"]}


def j(v):
    if v is None:
        return ""
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def sheet(wb, title, header, rows, widths):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default=str(QA / "results/before/latest/results.json"))
    ap.add_argument("--after", default=str(QA / "results/after/latest/results.json"))
    ap.add_argument("--out", default=str(QA / "CRM_Test_Catalogue.xlsx"))
    a = ap.parse_args()
    B, A = results(a.before), results(a.after)
    cases, stories = load_cases(), load_stories()

    wb = Workbook()
    ws = wb.active
    ws.title = "How to use"
    for line in [
        "Nirmaan CRM - before/after test catalogue",
        "",
        "One row per test case and role on the 'Test cases' sheet. 'Expected (today)' is the behaviour of the CRM on its own site, verified by the baseline run.",
        "'Merge' says what the merged app must do: keep = identical; change = the plan changes it (see 'Expected after merge'); review = a person decides.",
        "Automated rows are filled by the runner (Before/After result + observed). Manual rows: follow the steps, then type pass/fail in the result column.",
        "Run:  QA_ENV=before .venv/bin/pytest   then after the merge   QA_ENV=after .venv/bin/pytest",
        "Compare:  .venv/bin/python tools/compare_runs.py results/before/latest/results.json results/after/latest/results.json",
        "Stories:  .venv/bin/python tools/story_fit.py results/<env>/latest/results.json",
        "Role keys: " + ", ".join(f"{k} = {v}" for k, v in ROLE_NAMES.items()),
    ]:
        ws.append([line])
    ws.column_dimensions["A"].width = 150
    ws["A1"].font = Font(bold=True, size=14)

    rows = []
    for c in cases:
        for role in c["roles"]:
            b, af = B.get((c["id"], role)), A.get((c["id"], role))
            rows.append([
                c["id"], ROLE_NAMES.get(role, role), c["suite"], c["area"], c["feature"], c["title"], c["priority"],
                "manual" if c["check"] == "manual" else f"auto ({c['type']})",
                "\n".join(c.get("preconditions") or []), "\n".join(f"{i}. {s}" for i, s in enumerate(c["steps"], 1)),
                j(expected_for(c, role, "before")), c["merge"],
                j(expected_for(c, role, "after")) if c["merge"] == "change" else "same as today",
                c.get("phase", ""), ", ".join(c.get("stories", [])), c.get("notes", ""),
                b["status"] if b else "", j(b.get("observed")) if b else "",
                af["status"] if af else "", j(af.get("observed")) if af else "",
                "", "", "",
            ])
    ws = sheet(wb, "Test cases",
               ["Case ID", "Role", "Suite", "Area", "Feature", "Title", "Priority", "How", "Preconditions", "Steps",
                "Expected (today)", "Merge", "Expected after merge", "Plan phase", "User stories", "Notes",
                "Before result", "Before observed", "After result", "After observed", "Tester", "Date", "Comments"],
               rows, [16, 16, 8, 11, 15, 40, 7, 10, 30, 50, 35, 8, 35, 6, 18, 40, 9, 30, 9, 30, 12, 11, 30])
    dv = DataValidation(type="list", formula1='"pass,fail,error,manual,blocked,n/a"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"Q2:Q{ws.max_row}")
    dv.add(f"S2:S{ws.max_row}")
    for row in ws.iter_rows(min_row=2):
        for idx in (16, 18):
            v = row[idx].value
            row[idx].fill = PASS if v == "pass" else FAIL if v in ("fail", "error") else MAN if v == "manual" else PatternFill()

    # role matrix from route cases
    roles = ["admin", "sales", "est_user", "est_lead", "norole"]
    mrows = []
    for c in cases:
        if c["check"] != "ui_route" or c.get("params", {}).get("cold"):
            continue
        mrows.append([c["params"]["path"], c["feature"], c["id"]] +
                     [j(expected_for(c, r, "before")) if r in c["roles"] else "" for r in roles])
    sheet(wb, "Role matrix", ["Route (/crm...)", "Feature", "Case"] + [ROLE_NAMES[r] for r in roles], mrows,
          [42, 16, 16, 14, 14, 16, 16, 14])

    fit_b = _fits(a.before)
    fit_a = _fits(a.after)
    srows = [[s["id"], s["role"], s["story"], "\n".join(s.get("acceptance", [])), ", ".join(s["cases"]),
              "\n".join(f"{k}: {v}" for k, v in (s.get("gaps") or {}).items()), s.get("merge_note", ""),
              fit_b.get(s["id"], ""), fit_a.get(s["id"], "")] for s in stories]
    sheet(wb, "User stories", ["Story", "Role", "Story", "Acceptance criteria", "Cases", "Known gaps", "Merge note",
                               "Fit (before)", "Fit (after)"], srows, [12, 18, 50, 50, 30, 50, 40, 14, 14])

    grows = []
    for s in stories:
        for gid, why in (s.get("gaps") or {}).items():
            c = next((x for x in cases if x["id"] == gid), None)
            grows.append([gid, s["id"], why, c["merge"] if c else "", c.get("phase", "") if c else "",
                          c["priority"] if c else ""])
    sheet(wb, "Known gaps", ["Case", "Story", "What is wrong today", "Merge", "Plan phase", "Priority"], grows,
          [16, 12, 80, 9, 9, 9])

    wb.save(a.out)
    print(f"{len(rows)} case rows, {len(srows)} stories -> {a.out}")


def _fits(path):
    if not path or not Path(path).exists():
        return {}
    import csv
    f = Path(path).parent / "story_fit.csv"
    if not f.exists():
        return {}
    return {r["story"]: r["fit"] for r in csv.DictReader(open(f))}


if __name__ == "__main__":
    main()
