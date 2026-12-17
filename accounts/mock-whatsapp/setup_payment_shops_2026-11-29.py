#!/usr/bin/env python3
"""Create + hire the four payment-eval shops for the 29 Nov 2026 run.

Each shop: 5 customers, all with a balance (so all five get a 10:00 reminder),
Kiran hired, and the UPI payment detail set from config.

Writes runs/shops-2026-11-29.json with seller id, parties (name/chat/person),
tally and hire transcript markers.
"""
import json
import os
import sys
import time

from mockwa import MockWA

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "runs", "shops-2026-11-29.json")

TALLY = [
    (48000, "2025-12-10"),
    (25000, "2026-04-05"),
    (12000, "2026-11-10"),
    (8000, "2026-11-25"),
    (4000, "2026-11-20"),
]
UPI = "deccanwire@okhdfcbank"


def wait_button(c, sid, pred, timeout=150, base=None):
    """Wait for a button card. `base` must be the message-id set captured BEFORE
    the action that triggers the card; without it a card that arrives during the
    caller's own sleep is invisible."""
    t0 = time.time()
    seen = set(base) if base is not None else {m["id"] for m in (c.zochief(sid) or [])}
    while time.time() - t0 < timeout:
        for m in c.zochief(sid) or []:
            if m["id"] in seen:
                continue
            seen.add(m["id"])
            if m.get("buttons") and any(pred(b) for b in m["buttons"]):
                return m
        time.sleep(3)
    raise TimeoutError("button not found")


def hire(c, sid, name="Kiran"):
    """consent Yes -> worker name -> setup Confirm. Returns the plan card text."""
    base = {m["id"] for m in (c.zochief(sid) or [])}
    c.owner_send(sid, "send payment reminders")
    card = wait_button(c, sid, lambda b: b.get("id") == "zochief:run:remind.debtors", base=base)
    c.owner_tap(sid, "zochief:run:remind.debtors", "Yes", card["id"])
    time.sleep(2)
    base = {m["id"] for m in (c.zochief(sid) or [])}
    c.owner_send(sid, name)
    card = wait_button(c, sid, lambda b: b.get("id") == "zochief:setup:confirm:remind.debtors", base=base)
    c.owner_tap(sid, "zochief:setup:confirm:remind.debtors", "Confirm", card["id"])
    time.sleep(2)
    t0 = time.time()
    while time.time() - t0 < 120:
        for m in c.zochief(sid) or []:
            if m["id"] in base:
                continue
            if "plan for today" in (m.get("text") or "") or "Here's my plan" in (m.get("text") or ""):
                return m.get("text")
        time.sleep(3)
    return None


def set_payment_details(c, sid, upi=UPI):
    base = {m["id"] for m in (c.zochief(sid) or [])}
    c.owner_send(sid, "payment details add karo")
    time.sleep(2)
    # a status card carrying the setup Change button appears
    card = None
    t0 = time.time()
    while time.time() - t0 < 90:
        for m in c.zochief(sid) or []:
            if m["id"] in base:
                continue
            if m.get("buttons") and any(b.get("id") == "zochief:setup:change:remind.debtors" for b in m["buttons"]):
                card = m
        if card:
            break
        time.sleep(3)
    if not card:
        return False
    c.owner_tap(sid, "zochief:setup:change:remind.debtors", "Change", card["id"])
    time.sleep(2)
    pick = None
    t0 = time.time()
    while time.time() - t0 < 60:
        for m in c.zochief(sid) or []:
            if m.get("list") and any(r.get("id") == "zochief:setup:change:remind.debtors:payment_details"
                                     for s in m["list"].get("sections", []) for r in s.get("rows", [])):
                pick = m
        if pick:
            break
        time.sleep(3)
    if not pick:
        return False
    c.owner_pick(sid, "zochief:setup:change:remind.debtors:payment_details", "Payment details", pick["id"])
    time.sleep(2)
    base = {m["id"] for m in (c.zochief(sid) or [])}
    c.owner_send(sid, upi)
    time.sleep(2)
    card = wait_button(c, sid, lambda b: b.get("title") == "Haan" and "payment_details" in b.get("id", ""), base=base)
    b = [x for x in card["buttons"] if x.get("title") == "Haan"][0]
    c.owner_tap(sid, b["id"], "Haan", card["id"])
    time.sleep(3)
    return True


def make_shop(c, idx):
    r = c.create_seller(
        business_type="Electrical goods distributor",
        sells="wires, switches, MCBs to shops and electricians",
        name=f"QA Payments 29 Nov {idx}",
        city="Hyderabad", groups=0, dms=5, members_per_group=1,
        days=30, languages=["Hinglish", "English"], seed=20261200 + idx,
    )
    sid = r.get("id") or r.get("seller", {}).get("id")
    d = c.wait_ready(sid, timeout=600)
    owner = [p for p in d["people"] if p["kind"] == "owner"][0]
    people = [p for p in d["people"] if p["kind"] == "customer"]
    chats = {ch["id"]: ch for ch in d["chats"]}
    parties = []
    for ch in d["chats"]:
        cust = [pid for pid in ch["members"] if pid != owner["id"]]
        if len(cust) != 1:
            raise RuntimeError(f"chat {ch['name']} has {len(cust)} customers")
        pid = cust[0]
        person = [p for p in people if p["id"] == pid][0]
        parties.append({"name": person["business_name"] or person["name"],
                        "person_name": person["name"],
                        "chat": ch["id"], "id": pid,
                        "language": person.get("language")})
    rows = [{"id": p["id"], "owes_rupees": TALLY[i][0], "oldest_bill": TALLY[i][1]}
            for i, p in enumerate(parties)]
    c.set_tally(sid, rows)
    plan = hire(c, sid)
    details = set_payment_details(c, sid)
    return {"seller": sid, "name": d["seller"]["name"], "parties": parties,
            "tally": TALLY, "plan_text": plan, "payment_details": details}


def collect(c, sid, label):
    """Metadata for a shop that is already created + hired."""
    d = c.seller(sid)
    owner = [p for p in d["people"] if p["kind"] == "owner"][0]
    people = [p for p in d["people"] if p["kind"] == "customer"]
    parties = []
    for ch in d["chats"]:
        cust = [pid for pid in ch["members"] if pid != owner["id"]]
        if len(cust) != 1:
            continue
        person = [p for p in people if p["id"] == cust[0]][0]
        parties.append({"name": person["business_name"] or person["name"],
                        "person_name": person["name"], "chat": ch["id"], "id": person["id"],
                        "language": person.get("language"),
                        "owes": (person.get("owes_paise") or 0) / 100})
    plan = next((m.get("text") for m in reversed(c.zochief(sid) or [])
                 if "Here's my plan" in (m.get("text") or "")), None)
    return {"seller": sid, "label": label, "name": d["seller"]["name"], "parties": parties,
            "plan_text": plan, "payment_details": True}


def main():
    c = MockWA()
    shops = []
    existing = sys.argv[1] if len(sys.argv) > 1 else None
    if existing:
        shops.append(collect(c, existing, "pay1"))
        print("collected existing pay1", existing, flush=True)
        first = 2
    else:
        first = 1
    for i in range(first, 5):
        print(f"=== shop {i} ===", flush=True)
        shop = make_shop(c, i)
        shop["label"] = f"pay{i}"
        shops.append(shop)
        print(json.dumps({k: shop[k] for k in ("seller", "name", "payment_details", "plan_text")},
                         ensure_ascii=False)[:600], flush=True)
        for p in shop["parties"]:
            print("   ", p["name"], p["id"], p["chat"], p["language"], flush=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"created": "2026-11-29", "shops": shops}, open(OUT, "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
