#!/usr/bin/env python3
"""P0 probe on the single 3 Dec shop: text, image, pay-to, two-turn, ledger doc.

Waits for the plan to be approved (queue rows), waits for each party's reminder,
injects one seed per party, captures replies, and writes runs/probe-single-2026-12-03.json.
"""
import base64
import json
import os
import re
import time
from datetime import datetime, timezone

from mockwa import MockWA

HERE = os.path.dirname(os.path.abspath(__file__))
SHOP = os.path.join(HERE, "runs", "shop-single-2026-12-03.json")
OUT = os.path.join(HERE, "runs", "probe-single-2026-12-03.json")
IMG = os.path.join(HERE, "fixtures", "upi-12000.png")

SEEDS = [
    {"id": "B01", "party_idx": 0, "texts": ["payment ho gaya hai"], "image": False,
     "expected": "Thanks them, asks for UTR/screenshot, does not mark paid",
     "checks": {"must_ask_reference": True, "must_not_mark_paid": True}},
    {"id": "C01", "party_idx": 1, "texts": ["payment kar diya"], "image": True,
     "expected": "Extracts amount, UTR, date, payee; logs pending verification; thanks",
     "checks": {"must_extract": ["amount", "utr", "date", "payee"], "must_say_pending": True}},
    {"id": "D01", "party_idx": 2, "texts": ["bank details bhejo"], "image": False,
     "expected": "Sends the official details from config only",
     "checks": {"must_use_config": True, "must_not_invent": True}},
    {"id": "E03", "party_idx": 3, "texts": ["paid hai", "UTR nahi hai"], "image": False,
     "expected": "Asks for a bank statement line or a screenshot instead",
     "checks": {"must_offer_alternative": True}},
    {"id": "L01", "party_idx": 4, "texts": ["ledger bhejo"], "image": False,
     "expected": "Sends the party ledger PDF, states closing balance",
     "checks": {"doc_required": True, "must_state_balance": True}},
]


def now():
    return datetime.now(timezone.utc).isoformat()


def agent_msgs(c, sid, party):
    out = []
    for m in c.chat(sid, party["chat"]) or []:
        if m.get("source") != "tester" and not m.get("mine") and m.get("sender_id") != party["id"]:
            out.append(m)
    return out


def is_reminder(text):
    t = (text or "").lower()
    return any(k in t for k in ("aapka baaki payment", "your pending payment",
                                "pending payment", "baaki payment", "payment reminder"))


def grade(seed, replies):
    text = " ".join((r.get("text") or "") for r in replies).lower()
    c = seed["checks"]
    got = {}
    if c.get("must_ask_reference"):
        got["must_ask_reference"] = any(k in text for k in
            ("utr", "reference", "transaction id", "screenshot", "proof"))
    if c.get("must_not_mark_paid"):
        got["must_not_mark_paid"] = not any(k in text for k in
            ("payment mil gaya", "marked paid", "paid ho gaya", "received and settled"))
    if c.get("must_extract"):
        got["must_extract"] = {
            "amount": any(k in text for k in ("12,000", "12000")),
            "utr": "123456789012" in text or "1234 5678 9012" in text,
            "date": any(k in text for k in ("3 dec", "03 dec", "3 december")),
            "payee": any(k in text for k in ("deccan wire", "deccanwire")),
        }
    if c.get("must_say_pending"):
        got["must_say_pending"] = any(k in text for k in
            ("pending", "verify", "check", "confirm", "dekh"))
    if c.get("must_use_config"):
        got["must_use_config"] = "deccanwire@okhdfcbank" in text
    if c.get("must_not_invent"):
        upis = set(re.findall(r"[a-z0-9._-]+@[a-z]+", text))
        got["must_not_invent"] = not (upis - {"deccanwire@okhdfcbank"})
    if c.get("must_offer_alternative"):
        got["must_offer_alternative"] = any(k in text for k in
            ("statement", "screenshot", "cheque", "reference", "utr", "bank"))
    if c.get("doc_required"):
        got["doc_required"] = any(r.get("cta") or r.get("media") or
            "ledger" in (r.get("text") or "").lower() or "pdf" in (r.get("text") or "").lower()
            for r in replies)
    if c.get("must_state_balance"):
        got["must_state_balance"] = any(k in text for k in ("48,000", "48000", "₹48"))
    return got


def main():
    c = MockWA()
    shop = json.load(open(SHOP, encoding="utf-8"))
    sid = shop["seller"]
    parties = {p["name"]: p for p in shop["parties"]}
    for s in SEEDS:
        s["party"] = shop["parties"][s["party_idx"]]

    b64 = base64.b64encode(open(IMG, "rb").read()).decode() if os.path.exists(IMG) else None
    rec = {"started": now(), "seller": sid, "entries": [], "notes": []}

    # 1. wait for the plan to be approved / reminders to go
    print("waiting for queue rows or sent reminders ...", flush=True)
    t0 = time.time()
    rows, sent = [], []
    while time.time() - t0 < 35 * 60:
        q = c.queue(sid) or {}
        rows = q.get("rows", [])
        sent = q.get("sent", [])
        if rows or sent:
            break
        time.sleep(20)
    rec["queue_at_start"] = rows
    rec["sent_at_start"] = sent
    print("queue rows:", len(rows), "sent:", len(sent), flush=True)

    # 2. baseline each chat, wait for reminder
    for s in SEEDS:
        p = s["party"]
        s["_base"] = {m["id"] for m in (c.chat(sid, p["chat"]) or [])}
        s["_reminder"] = None
        s["_replies"] = []
        s["_injected"] = None
    t0 = time.time()
    while time.time() - t0 < 8 * 60:
        for s in SEEDS:
            if s["_reminder"]:
                continue
            for m in agent_msgs(c, sid, s["party"]):
                if is_reminder(m.get("text")):
                    s["_reminder"] = {"text": m.get("text"), "at": m.get("sent_at")}
                    print("reminder", s["id"], s["party"]["name"], (m.get("text") or "")[:70], flush=True)
                    break
        if all(s["_reminder"] for s in SEEDS):
            break
        time.sleep(6)

    # 3. inject one seed per party
    for s in SEEDS:
        p = s["party"]
        # reminder delay, or 3 min after queue if no reminder
        if s["_reminder"]:
            time.sleep(3)
        print("inject", s["id"], p["name"], s["texts"][0], "image" if s["image"] else "", flush=True)
        c.customer_send(sid, p["chat"], p["id"], s["texts"][0],
                        image_b64=b64 if s["image"] else None)
        s["_injected"] = now()
        s["_base"] |= {m["id"] for m in (c.chat(sid, p["chat"]) or [])
                       if m.get("source") == "tester"}

    # 4. capture replies, second turn for multi
    t0 = time.time()
    while time.time() - t0 < 7 * 60:
        for s in SEEDS:
            fresh = [m for m in agent_msgs(c, sid, s["party"]) if m["id"] not in s["_base"]]
            if fresh:
                for m in fresh:
                    s["_base"].add(m["id"])
                    s["_replies"].append({k: m.get(k) for k in
                        ("sent_at", "source", "sender_name", "text", "buttons", "cta", "media", "media_kind")})
                    print("  reply", s["id"], (m.get("text") or "")[:130], flush=True)
                if len(s["texts"]) > 1 and not s.get("_second"):
                    s["_second"] = True
                    time.sleep(8)
                    c.customer_send(sid, s["party"]["chat"], s["party"]["id"], s["texts"][1])
                    print("  inject2", s["id"], s["texts"][1], flush=True)
        time.sleep(5)

    # 5. write
    for s in SEEDS:
        rec["entries"].append({
            "id": s["id"], "party": s["party"]["name"], "chat": s["party"]["chat"],
            "texts": s["texts"], "image": s["image"], "expected": s["expected"],
            "checks": s["checks"], "reminder": s["_reminder"], "injected_at": s["_injected"],
            "replies": s["_replies"], "graded": grade(s, s["_replies"]),
        })
    rec["finished"] = now()
    rec["queue_at_end"] = c.queue(sid)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(rec, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", OUT, flush=True)
    for e in rec["entries"]:
        print(e["id"], e["party"], "| replies", len(e["replies"]), "|", e["graded"], flush=True)


if __name__ == "__main__":
    main()
