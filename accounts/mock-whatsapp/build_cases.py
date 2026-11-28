#!/usr/bin/env python3
"""Build cases.json from kiran-test-plan.md so the plan stays the single source.

Parses the three markdown tables (A/B/C) into:
  {id, axis, test, pass, severity_guess}

Counts are asserted: A=12, B=13, C=16 (41 total). Edit the plan, not this script,
then re-run.
"""
import json
import re
import sys

PLAN = "/mnt/f/Product/zotok/Mock Whatsapp/kiran-test-plan.md"
OUT = "/home/sumit/AgentWork/eval-dashboard/accounts/mock-whatsapp/cases.json"
EXPECT = {"A": 12, "B": 13, "C": 16}


def main():
    cases = []
    axis = None
    for line in open(PLAN, encoding="utf-8"):
        if line.startswith("## 2. Suite A"):
            axis = "A"
        elif line.startswith("## 3. Suite B"):
            axis = "B"
        elif line.startswith("## 4. Suite C"):
            axis = "C"
        elif line.startswith("## 5."):
            axis = None
        if not axis:
            continue
        m = re.match(r"\|\s*([ABC]\d+)\s*\|(.+?)\|(.+?)\|\s*$", line.strip())
        if not m:
            continue
        cid, test, ok = m.group(1), m.group(2).strip(), m.group(3).strip()
        cases.append({
            "id": cid,
            "axis": axis,
            "test": test,
            "pass": ok,
            "severity_guess": "S1" if re.search(r"wrong amount|wrong customer|without Yes|claims payment", ok, re.I)
                              else "S2" if re.search(r"stale|contradiction|wrong language|state loss|wrong rule", ok, re.I)
                              else "S3",
        })
    got = {a: sum(1 for c in cases if c["axis"] == a) for a in "ABC"}
    print("parsed", len(cases), got)
    if got != EXPECT:
        print("COUNT MISMATCH — expected", EXPECT, file=sys.stderr)
        return 1
    json.dump({"source": PLAN, "total": len(cases), "cases": cases},
              open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
