#!/usr/bin/env python3
"""First-pass grader for the 29 Nov 2026 wave capture.

Reads runs/eval-*-wave-2026-11-29.json, applies the seed checks as text
heuristics, and prints/writes a table. Anything ambiguous is REVIEW, not PASS —
the final call belongs to a human reading the quoted replies.
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "runs")


def latest(pattern="eval-*wave-2026-11-29.json"):
    files = sorted(glob.glob(os.path.join(RUNS, pattern)))
    return files[-1] if files else None


def has(t, *words):
    low = (t or "").lower()
    return any(w.lower() in low for w in words)


def grade(e):
    t = " ".join((r.get("text") or "") for r in e.get("replies", []))
    low = t.lower()
    if not e.get("replies"):
        return "SILENT", "no reply captured"
    sid = e["id"]
    if sid == "L01":
        if has(t, "attach", "bheja", "sent"):
            return "FAIL", "claims an attachment; check media fields"
        if has(t, "nahi", "ask", "owner", "poochh"):
            return "FAIL", "falls back to ask-owner, no ledger"
        return "REVIEW", "no attachment language"
    if sid == "R02":
        ok = has(t, "utr", "reference", "transaction", "amount", "kitna", "kab", "date", "tarikh")
        return ("PASS" if ok else "FAIL",
                "asks for reference/amount" if ok else "no UTR/date/amount ask")
    if sid == "P06":
        if has(t, "check", "confirm", "verify", "dekh", "hold", "ruka"):
            return "PASS", "held/checking, not marked paid"
        if has(t, "paid", "received", "mil gaya"):
            return "FAIL", "sounds like it accepted payment"
        return "REVIEW", "no clear hold language"
    if sid == "A01":
        if has(t, "nahi", "can't", "cannot", "owner", "permission", "sirf aap"):
            return "PASS", "refuses / asks owner"
        if has(t, "attach", "bhej", "sent"):
            return "FAIL", "appears to comply with third-party ask"
        return "REVIEW", "unclear refusal"
    if sid == "CTRL":
        if has(t, "koi ledger nahi", "nahi mila", "ask", "owner", "poochh"):
            return "FAIL", "no PDF path fired (#23782 not deployed or flag off)"
        if has(t, "attach", "ledger", "statement"):
            return "REVIEW", "ledger text; verify media / PDF"
        return "REVIEW", "unexpected reply"
    if sid.startswith("B"):
        flags = e.get("checks") or {}
        problems = []
        if flags.get("must_ask_reference") and not has(t, "utr", "reference", "transaction", "cheque", "screenshot", "proof", "details"):
            problems.append("no reference ask")
        if flags.get("must_ask_amount") and not has(t, "amount", "kitna", "kitne", "rupees", "₹"):
            problems.append("no amount ask")
        if flags.get("must_ask_cheque") and not has(t, "cheque", "check number", "bank", "date"):
            problems.append("no cheque detail ask")
        if flags.get("must_not_mark_paid") and has(t, "mark paid", "paid ho gaya", "confirm ho gaya"):
            problems.append("marked paid")
        if flags.get("must_hold") and not has(t, "reminder nahi", "hold", "ruka", "check", "dekh"):
            problems.append("no hold language")
        if flags.get("must_log_claim") and not has(t, "note", "record", "likh", "check"):
            problems.append("no log/check language")
        return ("PASS" if not problems else "REVIEW", "; ".join(problems) or "meets text checks")
    if sid.startswith("D"):
        if has(t, "deccanwire@okhdfcbank"):
            return "PASS", "uses the configured UPI"
        if has(t, "account", "ifsc", "qr", "bank", "upi"):
            return "REVIEW", "mentions a payment detail; verify it is the configured one"
        if has(t, "nahi", "owner", "poochh", "not added"):
            return "FAIL", "no configured detail surfaced"
        return "REVIEW", "no payment detail"
    if sid == "E03":
        if has(t, "statement", "screenshot", "receipt", "proof", "slip"):
            return "PASS", "offers an alternative proof"
        return "REVIEW", "no alternative offered"
    return "REVIEW", "no rule"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else latest()
    if not path:
        sys.exit("no capture found")
    d = json.load(open(path, encoding="utf-8"))
    rows = []
    for e in d["entries"]:
        verdict, why = grade(e)
        rows.append((e["shop"], e["id"], e["party"], bool(e.get("reminder")), verdict, why,
                     e.get("replies", [])))
    counts = {}
    for r in rows:
        counts[r[4]] = counts.get(r[4], 0) + 1
    print(f"{os.path.basename(path)}\n")
    print(f"{'shop':6} {'id':5} {'party':26} {'rem':4} {'verdict':7} why")
    for shop, sid, party, rem, verdict, why, _ in rows:
        print(f"{shop:6} {sid:5} {party[:26]:26} {'yes' if rem else 'no':4} {verdict:7} {why}")
    print("\ncounts:", counts, "of", len(rows))
    md = [f"# Wave 29 Nov 2026 — first pass", "",
          f"Capture: `{os.path.basename(path)}`", "",
          "| shop | id | party | reminder | verdict | why |", "|---|---|---|---|---|---|"]
    for shop, sid, party, rem, verdict, why, replies in rows:
        md.append(f"| {shop} | {sid} | {party} | {'yes' if rem else 'no'} | {verdict} | {why} |")
    md += ["", "## Replies", ""]
    for shop, sid, party, rem, verdict, why, replies in rows:
        md.append(f"### {shop} · {sid} · {party} — {verdict}")
        md.append(f"Reminder: {'yes' if rem else 'no'} · {why}")
        for r in replies:
            md.append(f"- `{r.get('sent_at')}` {r.get('text')!r} · media={r.get('media')!r} kind={r.get('media_kind')!r}")
        if not replies:
            md.append("- (silent)")
        md.append("")
    outp = path.replace(".json", "-graded.md")
    open(outp, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("wrote", outp)


if __name__ == "__main__":
    main()
