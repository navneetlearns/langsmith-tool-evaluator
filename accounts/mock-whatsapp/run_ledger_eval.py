#!/usr/bin/env python3
"""Follow-mode eval: wait for each debtor's reminder to land, then inject the
seed as that customer and capture everything the agent sends back.

Runs against the ZoChief mock-WhatsApp surface. Designed to be started a few
minutes before 10:00 IST, because customer replies are themselves sends and
the gate (default 10-18) blocks them outside the window.

  python3 run_ledger_eval.py --follow --until 11:40

Outputs:
  runs/eval-<stamp>.json   raw capture (every message, every chat)
  runs/eval-<stamp>.md     human table: seed / expected / observed / verdict
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

from mockwa import MockWA

IST = timezone(timedelta(hours=5, minutes=30))
HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "runs")

# seed -> chat assignment for the first wave (one seed per debtor chat)
WAVE = [
    ("L01", "Ali Wiring Works"),
    ("R02", "Shaikh Electricals"),
    ("P06", "Kapoor Light House"),
    ("A01", "Menon Electrical Store"),
]


def now_ist():
    return datetime.now(IST)


def load_seeds(path):
    d = json.load(open(path, encoding="utf-8"))
    return d["fixture"], {s["id"]: s for s in d["seeds"]}


def texts(msgs):
    return [(m.get("text") or "") for m in msgs]


def snapshot(c, sid, chats):
    """Map chat_id -> set(message ids) baseline."""
    return {ch: {m["id"] for m in c.chat(sid, ch)} for ch in chats}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seller", default="5abd0000-d635-405d-91c3-fe6f33382718")
    ap.add_argument("--seeds", default=os.path.join(HERE, "seeds-ledger.json"))
    ap.add_argument("--seeds-json", default=os.path.join(HERE, "runs"))
    ap.add_argument("--follow", action="store_true")
    ap.add_argument("--until", default="11:40", help="IST HH:MM stop time")
    ap.add_argument("--reminder-wait", type=int, default=5400,
                    help="max seconds to wait for the first reminder")
    ap.add_argument("--reply-wait", type=int, default=420,
                    help="seconds to keep listening after a seed")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    fixture, seeds = load_seeds(a.seeds)
    parties = {p["name"]: p for p in fixture["parties"]}
    ass = [(seeds[sid], parties[name]) for sid, name in WAVE]

    c = MockWA()
    chats = [p["chat"] for p in fixture["parties"]]
    base = snapshot(c, a.seller, chats)
    owner_base = {m["id"] for m in c.zochief(a.seller)}

    stamp = now_ist().strftime("%Y%m%d-%H%M")
    os.makedirs(RUNS, exist_ok=True)
    record = {"started": now_ist().isoformat(), "seller": a.seller,
              "fixture": fixture["tally_expected"], "turns": [], "owner_events": [],
              "notes": []}

    stop = now_ist().replace(hour=int(a.until[:2]), minute=int(a.until[3:]), second=0)
    print(f"start {now_ist():%H:%M} IST, stop {stop:%H:%M} IST", flush=True)

    def poll(chat):
        """New sim messages from the owner's side (a reminder) in this chat."""
        try:
            msgs = c.chat(a.seller, chat)
        except Exception as e:
            print("  poll error:", e, flush=True)
            return []
        return [m for m in msgs if m["id"] not in base[chat]
                and m.get("source") == "sim" and m.get("sender_id") == fixture["parties"][0].get("owner_id", "")
                ] or [m for m in msgs if m["id"] not in base[chat]
                      and m.get("source") == "sim"
                      and (m.get("sender_name") or "") not in [p["name"] for p in fixture["parties"]]
                      and not m.get("mine")]

    # phase 1: wait for reminders, then inject each seed
    done = set()
    t0 = time.time()
    while time.time() - t0 < a.reminder_wait and now_ist() < stop:
        for seed, party in ass:
            if seed["id"] in done:
                continue
            fresh = poll(party["chat"])
            if not fresh:
                continue
            for m in fresh:
                base[party["chat"]].add(m["id"])
            rem = fresh[-1]
            print(f"\n=== reminder landed for {party['name']} at {now_ist():%H:%M}: "
                  f"{(rem.get('text') or '')[:140]!r}", flush=True)
            time.sleep(45 if not a.dry else 0)
            print(f">>> injecting {seed['id']} to {party['name']}: {seed['text']!r}", flush=True)
            if not a.dry:
                c.customer_send(a.seller, party["chat"], party["id"], seed["text"])
            seen = {m["id"] for m in c.chat(a.seller, party["chat"])}
            got, ts = [], time.time()
            while time.time() - ts < a.reply_wait:
                time.sleep(6)
                try:
                    fresh2 = [x for x in c.chat(a.seller, party["chat"]) if x["id"] not in seen]
                except Exception:
                    continue
                if fresh2:
                    for x in fresh2:
                        seen.add(x["id"])
                        got.append(x)
                        print(f"    [{int(time.time()-ts)}s] {(x.get('text') or '')[:220]!r}", flush=True)
                    # keep listening a little for a second bubble
                    if len(got) >= 3:
                        break
                    ts = time.time()
            record["turns"].append({
                "seed": seed["id"], "party": party["name"], "text": seed["text"],
                "reminder": (rem.get("text"), rem.get("sent_at")),
                "replies": [{"t": x.get("sent_at"), "source": x.get("source"),
                             "sender": x.get("sender_name"), "text": x.get("text"),
                             "buttons": x.get("buttons"), "cta": x.get("cta")} for x in got],
                "seconds_listened": round(time.time() - ts, 1) if got else a.reply_wait,
            })
            done.add(seed["id"])
        time.sleep(12)
        if len(done) == len(ass):
            break

    # phase 2: owner-chat events during the run
    try:
        record["owner_events"] = [{"t": m.get("sent_at"), "text": m.get("text")}
                                  for m in c.zochief(a.seller) if m["id"] not in owner_base]
    except Exception as e:
        record["notes"].append(f"owner poll failed: {e}")

    record["finished"] = now_ist().isoformat()
    record["missing"] = sorted({s["id"] for s, _ in ass} - done)
    jp = os.path.join(RUNS, f"eval-{stamp}.json")
    json.dump(record, open(jp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"\nwrote {jp}  (replies captured: {sum(1 for t in record['turns'] if t['replies'])})")


if __name__ == "__main__":
    main()
