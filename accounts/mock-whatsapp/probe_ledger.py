#!/usr/bin/env python3
"""Cheapest-hypothesis probe: does a customer 'ledger bhejo' get any reply at all?

Sends one customer message, then polls the chat for new non-tester messages for
N seconds and dumps the raw JSON of each, so attachments/cta/buttons are visible.
"""
import json
import sys
import time

from mockwa import MockWA

SID = "5abd0000-7ba1-438f-9360-4f0607f2ca19"
CHAT = "61d251a6-51a3-5fe4-bf38-b7a2c2d43ef0"          # Aman Electricals
CUST = "5a31699b-ecd9-577b-956d-aecaf8ed0be0"
TEXT = sys.argv[1] if len(sys.argv) > 1 else "ledger bhejo"
WAIT = int(sys.argv[2]) if len(sys.argv) > 2 else 300

c = MockWA()
before = c.chat(SID, CHAT)
seen = {m["id"] for m in before}
print(f"baseline messages: {len(before)}")
print(f"last 3 before:")
for m in before[-3:]:
    print("  ", m.get("source"), m.get("sender_name"), "|", (m.get("text") or "")[:90])

print(f"\n>>> sending as customer: {TEXT!r}\n")
c.customer_send(SID, CHAT, CUST, TEXT)

t0 = time.time()
new = []
while time.time() - t0 < WAIT:
    time.sleep(5)
    try:
        msgs = c.chat(SID, CHAT)
    except Exception as e:
        print("poll error:", e)
        continue
    fresh = [m for m in msgs if m["id"] not in seen]
    if fresh:
        for m in fresh:
            seen.add(m["id"])
            new.append(m)
            print(f"[{int(time.time()-t0):3d}s] source={m.get('source')} sender={m.get('sender_name')} "
                  f"type={m.get('type')} ack={m.get('ack')}")
            print("     text:", (m.get("text") or "")[:400])
            for k in ("buttons", "list", "cta", "media", "attachment", "document", "file"):
                if m.get(k):
                    print(f"     {k}:", json.dumps(m[k], ensure_ascii=False)[:400])
        print()

print(f"\n=== {len(new)} new message(s) in {int(time.time()-t0)}s ===")
if not new:
    print("NO REPLY — customer ingress did not produce an agent message.")
    sys.exit(2)
