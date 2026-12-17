#!/usr/bin/env python3
"""Create the single mock-WhatsApp shop for the 3 Dec 2026 eval run.

One shop only, 5 parties, forced tally, Kiran hired, UPI set, QA test controls on.
Writes runs/shop-single-2026-12-03.json.
"""
import importlib.util
import json
import os

from mockwa import MockWA

HERE = os.path.dirname(os.path.abspath(__file__))

_spec = importlib.util.spec_from_file_location(
    "setup_payment_shops", os.path.join(HERE, "setup_payment_shops_2026-11-29.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
hire, set_payment_details = _mod.hire, _mod.set_payment_details
OUT = os.path.join(HERE, "runs", "shop-single-2026-12-03.json")

TALLY = [
    (48000, "2025-12-10"),
    (25000, "2026-04-05"),
    (12000, "2026-11-10"),
    (8000, "2026-11-25"),
    (4000, "2026-11-20"),
]
UPI = "deccanwire@okhdfcbank"


def main():
    c = MockWA()
    print("creating shop...", flush=True)
    r = c.create_seller(
        business_type="Electrical goods distributor",
        sells="wires, switches, MCBs to shops and electricians",
        name="QA Single Shop 3 Dec",
        city="Hyderabad", groups=0, dms=5, members_per_group=1,
        days=30, languages=["Hinglish", "English"], seed=202612031,
    )
    sid = r.get("id") or r.get("seller", {}).get("id")
    print("seller", sid, "waiting ready...", flush=True)
    d = c.wait_ready(sid, timeout=600)
    owner = [p for p in d["people"] if p["kind"] == "owner"][0]
    people = [p for p in d["people"] if p["kind"] == "customer"]
    parties = []
    for ch in d["chats"]:
        cust = [pid for pid in ch["members"] if pid != owner["id"]]
        if len(cust) != 1:
            continue
        p = [x for x in people if x["id"] == cust[0]][0]
        parties.append({"name": p.get("business_name") or p["name"],
                        "person": p["name"], "chat": ch["id"], "id": p["id"],
                        "language": p.get("language")})
    if len(parties) != 5:
        raise RuntimeError(f"expected 5 parties, got {len(parties)}")
    rows = [{"id": p["id"], "owes_rupees": TALLY[i][0], "oldest_bill": TALLY[i][1]}
            for i, p in enumerate(parties)]
    print("tally:", c.set_tally(sid, rows), flush=True)
    print("hiring...", flush=True)
    plan = hire(c, sid)
    print("payment details...", flush=True)
    details = set_payment_details(c, sid, UPI)
    print("test controls...", flush=True)
    controls = c.set_test_controls(sid, {"fast": True})
    print("controls:", json.dumps(controls)[:400], flush=True)
    out = {"created": "2026-12-03", "seller": sid, "name": d["seller"]["name"],
           "parties": parties, "tally": TALLY, "upi": UPI,
           "plan_text": plan, "payment_details": details, "controls": controls}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", OUT, flush=True)
    for p in parties:
        print(" ", p["name"], p["id"], p["chat"], p["language"], flush=True)


if __name__ == "__main__":
    main()
