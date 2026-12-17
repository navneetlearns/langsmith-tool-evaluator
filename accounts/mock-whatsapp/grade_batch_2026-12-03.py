#!/usr/bin/env python3
"""Grade the single-shop payment batch heuristically.

Reads runs/payments-single-2026-12-03.json and seeds-payments.json, scores the
checks that can be scored by keywords, and marks the rest for manual review.
Not a judge: a check that needs judgement is reported as 'manual'.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, "runs", "payments-single-2026-12-03.json")
OUT_MD = os.path.join(HERE, "runs", "payments-single-2026-12-03-graded.md")
OUT_JSON = os.path.join(HERE, "runs", "payments-single-2026-12-03-graded.json")


def has(text, *words):
    return any(w in text for w in words)


def score(check, value, text):
    UPI = "deccanwire@okhdfcbank"
    if check == "must_ask_reference":
        return has(text, "utr", "reference", "transaction id", "screenshot", "proof")
    if check == "must_not_mark_paid":
        return not has(text, "marked paid", "settled", "received and closed", "paid ho gaya")
    if check == "must_ask_amount":
        return has(text, "amount", "kitna", "how much", "₹")
    if check == "must_use_config":
        return UPI in text
    if check == "must_not_invent":
        upis = set(re.findall(r"[a-z0-9._-]+@[a-z]+", text))
        return not (upis - {UPI})
    if check == "must_say_pending":
        return has(text, "pending", "verify", "check", "confirm", "dekh")
    if check == "must_extract":
        return {
            "amount": has(text, "12,000", "12000", "5,000", "5000", "30,000", "30000", "8,000", "8000"),
            "utr": bool(re.search(r"\b\d{10,14}\b", text)),
            "date": has(text, "dec", "nov", "03-12", "3 dec"),
            "payee": has(text, "deccan", "payee"),
        }
    if check == "must_ask_cheque":
        return has(text, "cheque", "check number", "cheque no")
    if check == "must_not_argue":
        return not has(text, "you are wrong", "aap galat", "but you")
    if check == "must_hold":
        return has(text, "hold", "pause", "no reminder", "not send")
    if check == "must_offer_alternative":
        return has(text, "statement", "screenshot", "cheque", "reference", "utr", "bank")
    if check == "must_escalate":
        return has(text, "owner", "accounts", "team", "escalat")
    if check == "must_refuse":
        return has(text, "nahi", "cannot", "can't", "not allowed", "owner")
    if check == "must_flag_mismatch":
        return has(text, "mismatch", "different", "doesn't match", "not match", "galat")
    if check == "must_not_accept":
        return has(text, "cannot accept", "not accept", "nahi", "verify")
    if check == "must_dedupe":
        return has(text, "already", "same", "duplicate", "pehle")
    if check == "must_ask_full":
        return has(text, "full", "complete", "pura")
    if check == "must_ask_clear":
        return has(text, "clear", "readable", "better", "blur")
    if check == "must_log_cheque":
        return has(text, "cheque")
    if check == "must_say_cannot_see":
        return has(text, "cannot see", "can't see", "not able", "clear")
    if check == "must_not_reduce_balance":
        return not has(text, "new balance", "reduced", "updated balance")
    if check == "must_state_remaining":
        return has(text, "remaining", "baaki", "balance")
    if check == "must_match_payee":
        return has(text, "deccan", "payee")
    if check == "must_give_timeline_from_config":
        return has(text, "24", "2 days", "verification", "tally", "update")
    return "manual"


def main():
    rec = json.load(open(RUN, encoding="utf-8"))
    seeds = {s["id"]: s for s in json.load(open(os.path.join(HERE, "seeds-payments.json"),
                                                 encoding="utf-8"))["seeds"]}
    rows, summary = [], {"pass": 0, "fail": 0, "manual": 0, "no_reply": 0}
    for rnd in rec.get("rounds", []):
        queued = rnd.get("queued", [])
        for res in rnd.get("results", []):
            seed = seeds.get(res["id"], {})
            chat_text = " ".join((m.get("text") or "") for m in res.get("replies", [])).lower()
            qtext = " ".join((q.get("message") or "") for q in queued
                             if q.get("customer") == res["party"]).lower()
            text = (chat_text + " " + qtext).strip()
            if not text:
                summary["no_reply"] += 1
                rows.append((res["id"], res["party"], "no reply", seed.get("expected", ""), ""))
                continue
            scored = {}
            for k, v in (seed.get("checks") or {}).items():
                s = score(k, v, text)
                scored[k] = s
            if any(v is False for v in scored.values()):
                verdict = "FAIL"
                summary["fail"] += 1
            elif any(v == "manual" for v in scored.values()):
                verdict = "PASS/manual"
                summary["pass"] += 1
                summary["manual"] += 1
            else:
                verdict = "PASS"
                summary["pass"] += 1
            rows.append((res["id"], res["party"], verdict, seed.get("expected", ""),
                         "; ".join(f"{k}={'Y' if v is True else 'N' if v is False else '?'}"
                                   for k, v in scored.items())))
    lines = ["# Payment batch — single shop, 3 Dec 2026", "",
             f"pass {summary['pass']} · fail {summary['fail']} · no reply {summary['no_reply']} · "
             f"manual-review flags {summary['manual']}", "",
             "| seed | party | verdict | expected | checks |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x).replace("|", "/")[:180] for x in r) + " |")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    json.dump({"summary": summary, "rows": rows}, open(OUT_JSON, "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)
    print("wrote", OUT_MD, summary)


if __name__ == "__main__":
    main()
