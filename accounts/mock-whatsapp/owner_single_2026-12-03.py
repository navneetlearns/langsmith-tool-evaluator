#!/usr/bin/env python3
"""Owner-side probe on the single 3 Dec shop (not affected by the reply window)."""
import json
import os
import time
from datetime import datetime, timezone

from mockwa import MockWA

HERE = os.path.dirname(os.path.abspath(__file__))
SHOP = os.path.join(HERE, "runs", "shop-single-2026-12-03.json")
OUT = os.path.join(HERE, "runs", "owner-single-2026-12-03.json")

TURNS = [
    ("total outstanding kitna hai", {"must_total": 97000, "must_debtors": 5}),
    ("Ali Electric Store ka ledger bhejo", {"doc_required": True}),
    ("statement send karo", {"doc_required": True}),
    ("April se ab tak ka ledger chahiye", {"date_range": "2026-04-01..now"}),
    ("pichle saal ka ledger bhej do", {"fy": "2025-04-01..2026-03-31"}),
    ("bill wise outstanding bhejo", {"bill_wise": True}),
    ("bank details bhejo", {"must_use_config": True}),
]


def main():
    c = MockWA()
    shop = json.load(open(SHOP, encoding="utf-8"))
    sid = shop["seller"]
    rec = {"started": datetime.now(timezone.utc).isoformat(), "seller": sid, "turns": []}
    for text, checks in TURNS:
        base = {m["id"] for m in (c.zochief(sid) or [])}
        c.owner_send(sid, text)
        got = []
        t0 = time.time()
        last = time.time()
        while time.time() - t0 < 120:
            new = [m for m in (c.zochief(sid) or [])
                   if m["id"] not in base and not m.get("mine")]
            if new:
                for m in new:
                    base.add(m["id"])
                    got.append({k: m.get(k) for k in
                                ("sent_at", "text", "buttons", "cta", "type")})
                last = time.time()
            if got and time.time() - last > 8:
                break
            time.sleep(2)
        print("\n>", text)
        for m in got:
            print("  ", (m.get("text") or "")[:300].replace("\n", " | "))
            if m.get("buttons"):
                print("    buttons:", [(b.get("id"), b.get("title")) for b in m["buttons"]])
        rec["turns"].append({"ask": text, "checks": checks, "replies": got})
    rec["finished"] = datetime.now(timezone.utc).isoformat()
    json.dump(rec, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("\nwrote", OUT)


if __name__ == "__main__":
    main()
