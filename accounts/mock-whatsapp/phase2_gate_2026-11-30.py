#!/usr/bin/env python3
"""Probe gate for the 30 Nov payment wave.

Phase 1 runs the five pay1 seeds. This gate passes when at least 3 of the 5
parties got an agent reply, i.e. the customer reply path is alive. Anything
lower is a capability failure: do not spend the remaining 15 seeds.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "runs")


def main():
    pat = os.path.join(RUNS, "eval-*-pay-probe-2026-11-30.json")
    files = sorted(glob.glob(pat))
    if not files:
        print("no probe capture yet")
        return 2
    path = files[-1]
    d = json.load(open(path, encoding="utf-8"))
    entries = d.get("entries", [])
    replied = [e for e in entries if e.get("replies")]
    line = (f"{os.path.basename(path)}: {len(replied)}/{len(entries)} "
            f"probe seeds replied")
    print(line)
    with open(os.path.join(RUNS, "probe-gate-2026-11-30.txt"), "w",
              encoding="utf-8") as fh:
        fh.write(line + "\n")
    return 0 if len(replied) >= 3 else 1


if __name__ == "__main__":
    sys.exit(main())
