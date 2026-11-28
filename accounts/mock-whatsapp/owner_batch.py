#!/usr/bin/env python3
"""Batch owner-side probe: reads one turn per line from a file, prints replies."""
import json
import sys
import time

from mockwa import MockWA

SID = sys.argv[1]
turns_file = sys.argv[2]
out_file = sys.argv[3]

turns = [l.strip() for l in open(turns_file, encoding="utf-8") if l.strip()]
c = MockWA()
seen = {m["id"] for m in c.zochief(SID)}
out = []
for text in turns:
    print(f"\n>>> OWNER: {text}")
    c.owner_send(SID, text)
    got, t0 = [], time.time()
    while time.time() - t0 < 60:
        time.sleep(3)
        fresh = [m for m in c.zochief(SID) if m["id"] not in seen and not m.get("mine")]
        if fresh:
            for m in fresh:
                seen.add(m["id"])
                got.append(m)
                print(f"[{int(time.time()-t0):2d}s] {m.get('type')}:: {(m.get('text') or '')[:600]}")
                if m.get("buttons"):
                    print("   buttons:", [(b.get("id"), b.get("title")) for b in m["buttons"]])
                if m.get("cta"):
                    print("   cta:", m["cta"].get("text"), str(m["cta"].get("url"))[:80])
            break
    if not got:
        print("  (no reply in 60s)")
    out.append({"q": text,
                "a": [{"text": m.get("text"), "type": m.get("type"),
                       "buttons": m.get("buttons"), "cta": m.get("cta")} for m in got]})
    time.sleep(2)

json.dump(out, open(out_file, "w"), indent=1, ensure_ascii=False)
print(f"\nwrote {out_file}")
