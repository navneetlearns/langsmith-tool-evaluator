#!/usr/bin/env python3
"""Owner-side capability probe on the fresh eval shop: what can Kiran actually
answer about the ledger it has? Each turn is captured with buttons/cta."""
import json
import sys
import time

from mockwa import MockWA

SID = sys.argv[1] if len(sys.argv) > 1 else "5abd0000-d635-405d-91c3-fe6f33382718"
TURNS = [
    "Ali Wiring Works ka ledger bhejo",
    "total outstanding kitna hai",
    "bill wise outstanding bhejo",
]

c = MockWA()
seen = {m["id"] for m in c.zochief(SID)}
out = []
for text in TURNS:
    print(f"\n>>> OWNER: {text}")
    c.owner_send(SID, text)
    got, t0 = [], time.time()
    while time.time() - t0 < 75:
        time.sleep(3)
        fresh = [m for m in c.zochief(SID) if m["id"] not in seen and not m.get("mine")]
        if fresh:
            for m in fresh:
                seen.add(m["id"])
                got.append(m)
                print(f"[{int(time.time()-t0):2d}s] {m.get('type')}:: {(m.get('text') or '')[:500]}")
                if m.get("buttons"):
                    print("   buttons:", [(b.get("id"), b.get("title")) for b in m["buttons"]])
                if m.get("cta"):
                    print("   cta:", m["cta"].get("text"), m["cta"].get("url", "")[:80])
            break
    if not got:
        print("  (no reply in 75s)")
    out.append({"q": text, "a": [{"text": m.get("text"), "type": m.get("type"),
                                  "buttons": m.get("buttons"), "cta": m.get("cta")} for m in got],
                "latency_s": round(time.time() - t0, 1)})
    time.sleep(2)

json.dump(out, open("owner-probe.json", "w"), indent=1, ensure_ascii=False)
print("\nwrote owner-probe.json")
