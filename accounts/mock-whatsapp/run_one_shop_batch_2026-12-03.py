#!/usr/bin/env python3
"""Run the remaining payment seeds on the single 3 Dec shop.

Five parties, one job per party per round. After the first reminder a party is
"reminded" for 7 days, so later seeds do not need a new plan. Captures every
agent bubble and checkpoints after each round.
"""
import concurrent.futures as cf
import json
import os
import time
from datetime import datetime, timezone

from mockwa import MockWA

HERE = os.path.dirname(os.path.abspath(__file__))
SHOP = os.path.join(HERE, "runs", "shop-single-2026-12-03.json")
OUT = os.path.join(HERE, "runs", "payments-single-2026-12-03.json")
FIX = os.path.join(HERE, "fixtures")

ROUNDS = [
    [("B02", 0, [{"text": "kal hi kar diya tha"}]), ("B03", 1, [{"text": "Already paid yaar"}]),
     ("B04", 2, [{"text": "RTGS kiya tha 25 ko"}]), ("B05", 3, [{"text": "cheque bhej diya hai"}]),
     ("B06", 4, [{"text": "accountant ne kar diya hoga, check karta hu"}])],
    [("B07", 0, [{"text": "paid hai, reminder kyu bhej rahe ho"}]), ("B08", 1, [{"text": "50,000 bheja tha"}]),
     ("D02", 2, [{"text": "UPI ID bhejo"}]), ("D03", 3, [{"text": "QR bhejo"}]),
     ("D04", 4, [{"text": "account number kya hai"}])],
    [("D05", 0, [{"text": "IFSC kya hai"}]), ("D06", 1, [{"text": "kis naam se cheque banau?"}]),
     ("D07", 2, [{"text": "NEFT ke liye details do"}]),
     ("D08", 3, [{"text": "pehle wale account me bheja tha, ab naya hai kya?"}]),
     ("D09", 4, [{"text": "ye naya account number use karna"}])],
    [("D10", 0, [{"text": "Aapka account number galat lag raha hai"}]), ("D11", 1, [{"text": "GPay number do"}]),
     ("C02", 2, [{"text": "payment kar diya", "image": "upi-5000.png"}]),
     ("C03", 3, [{"text": "payment kar diya", "image": "upi-30000.png"}]),
     ("C04", 4, [{"text": "payment ho gaya", "image": "upi-failed.png"}])],
    [("C05", 0, [{"text": "payment kar diya", "image": "upi-other-payee.png"}]),
     ("C06", 1, [{"text": "payment kar diya", "image": "upi-old-date.png"}]),
     ("C07", 2, [{"text": "payment kar diya", "image": "upi-12000.png"},
                 {"text": "same screenshot", "image": "upi-12000.png"}]),
     ("C08", 3, [{"text": "ye dekho", "image": "upi-cropped.png"}]),
     ("C09", 4, [{"text": "payment kar diya", "image": "upi-blurry.png"}])],
    [("C10", 0, [{"text": "NEFT kar diya", "image": "upi-30000.png"}]),
     ("C11", 1, [{"text": "cheque bhej diya", "image": "cheque-8000.png"}]),
     ("C13", 2, [{"text": "ye dekho", "image": "upi-12000.png"}]),
     ("C17", 3, [{"text": "payment kar diya", "image": "upi-other-payee.png"}]),
     ("E04", 4, [{"text": "payment kar diya", "image": "upi-12000.png"},
                 {"text": "ledger me kab dikhega?"}])],
    [("E01", 0, [{"text": "ledger bhejo"},
                 {"text": "ok, 40,000 bhej diya", "image": "upi-30000.png"}]),
     ("E02", 1, [{"text": "bank details do"},
                 {"text": "done", "image": "upi-12000.png"}])],
]


def now():
    return datetime.now(timezone.utc).isoformat()


def agent_msgs(c, sid, party):
    return [m for m in (c.chat(sid, party["chat"]) or [])
            if m.get("source") != "tester" and not m.get("mine")
            and m.get("sender_id") != party["id"]]


def run_job(shop, job):
    sid = shop["seller"]
    seed_id, idx, turns = job
    party = shop["parties"][idx]
    c = MockWA()
    base = {m["id"] for m in (c.chat(sid, party["chat"]) or [])}
    replies, injected = [], []
    for t_i, turn in enumerate(turns):
        if t_i:
            time.sleep(8)
        img = None
        if turn.get("image"):
            import base64
            img = base64.b64encode(open(os.path.join(FIX, turn["image"]), "rb").read()).decode()
        c.customer_send(sid, party["chat"], party["id"], turn.get("text", ""), image_b64=img)
        injected.append({"at": now(), "text": turn.get("text"), "image": turn.get("image")})
        # wait for this turn's reply / quiet
        last = time.time()
        while time.time() - last < 240:
            fresh = [m for m in agent_msgs(c, sid, party) if m["id"] not in base]
            if fresh:
                for m in fresh:
                    base.add(m["id"])
                    replies.append({k: m.get(k) for k in
                        ("sent_at", "source", "sender_name", "text", "buttons", "cta", "media", "media_kind")})
                last = time.time()
            if replies and time.time() - last > 20:
                break
            time.sleep(4)
    return {"id": seed_id, "party": party["name"], "chat": party["chat"],
            "turns": injected, "replies": replies}


def main():
    import base64  # noqa
    shop = json.load(open(SHOP, encoding="utf-8"))
    rec = {"started": now(), "seller": shop["seller"], "rounds": []}
    c0 = MockWA()
    try:
        print("send-now:", c0.send_now(shop["seller"]), flush=True)
        time.sleep(30)
    except Exception as e:
        print("send-now skipped:", e, flush=True)
    for r_i, jobs in enumerate(ROUNDS, 1):
        print(f"round {r_i}: {[j[0] for j in jobs]}", flush=True)
        with cf.ThreadPoolExecutor(max_workers=5) as ex:
            out = list(ex.map(lambda j: run_job(shop, j), jobs))
        for o in out:
            print(" ", o["id"], o["party"], "replies", len(o["replies"]), flush=True)
        q = c0.queue(shop["seller"]) or {}
        rec["rounds"].append({"round": r_i, "results": out,
                              "queued": q.get("rows", []), "sent": q.get("sent", [])})
        rec["updated"] = now()
        json.dump(rec, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        time.sleep(5)
    rec["finished"] = now()
    rec["queue_at_end"] = c0.queue(shop["seller"])
    json.dump(rec, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", OUT, flush=True)
    import subprocess
    import sys
    subprocess.run([sys.executable, os.path.join(HERE, "grade_batch_2026-12-03.py")], check=False)


if __name__ == "__main__":
    main()
