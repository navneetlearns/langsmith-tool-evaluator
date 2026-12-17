#!/usr/bin/env python3
"""Inject a batch of customer seeds in parallel and capture every reply.

Unlike run_ledger_eval.py --follow this does not wait for a reminder: it is for
the case where the reminders already landed (or a fresh shop, for the payment
seeds). Pass a plan file:

  {"seller": "<id>", "label": "wave1",
   "entries": [{"id":"L01","party":"Ali","chat":"<chat>","sender":"<person>",
                "text":"ledger bhejo","expected":"..."}]}

  python3 run_seeds.py --plan runs/plan-wave1.json --timeout 420

Writes runs/eval-<stamp>.json (every message, every chat) and a .md table.
"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone

from mockwa import MockWA

IST = timezone(timedelta(hours=5, minutes=30))
HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "runs")


def now_ist():
    return datetime.now(IST)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--timeout", type=int, default=420, help="seconds to listen per chat")
    ap.add_argument("--quiet", type=int, default=25, help="seconds of silence before closing a chat")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    plan = json.load(open(a.plan, encoding="utf-8"))
    c = MockWA()
    sid = plan["seller"]
    entries = plan["entries"]

    stamp = now_ist().strftime("%Y%m%d-%H%M")
    os.makedirs(RUNS, exist_ok=True)

    base, reminders = {}, {}
    for e in entries:
        msgs = c.chat(sid, e["chat"]) or []
        base[e["chat"]] = {m["id"] for m in msgs}
        # last message from the seller side, before our seed, is the reminder/trigger
        owner_side = [m for m in msgs if m.get("source") == "sim" and not m.get("mine")]
        reminders[e["chat"]] = ({"text": owner_side[-1].get("text"),
                                 "sent_at": owner_side[-1].get("sent_at")}
                                if owner_side else None)
    owner_base = {m["id"] for m in (c.zochief(sid) or [])}

    print(f"start {now_ist():%H:%M:%S} IST · {plan.get('label', '')} · {len(entries)} seeds", flush=True)
    for e in entries:
        if a.dry:
            continue
        c.customer_send(sid, e["chat"], e["sender"], e["text"])
        print(f">>> {e['id']} -> {e['party']}: {e['text']!r}", flush=True)

    state = {e["chat"]: {"got": [], "last": time.time(), "start": time.time()} for e in entries}
    t_global = time.time()
    while time.time() - t_global < a.timeout:
        time.sleep(5)
        for e in entries:
            st = state[e["chat"]]
            if st["got"] and time.time() - st["last"] >= a.quiet:
                continue
            if time.time() - st["start"] >= a.timeout:
                continue
            try:
                msgs = c.chat(sid, e["chat"]) or []
            except Exception as ex:
                print("  poll error:", ex, flush=True)
                continue
            fresh = [m for m in msgs
                     if m["id"] not in base[e["chat"]]
                     and m.get("source") != "tester"
                     and not m.get("mine")]
            if fresh:
                for m in fresh:
                    base[e["chat"]].add(m["id"])
                    st["got"].append(m)
                    print(f"    [{int(time.time()-st['start'])}s] {e['id']} {(m.get('text') or '')[:200]!r}",
                          flush=True)
                st["last"] = time.time()
        if all(state[e["chat"]]["got"] and time.time() - state[e["chat"]]["last"] >= a.quiet
               for e in entries):
            break

    record = {"started": stamp, "label": plan.get("label"), "seller": sid,
              "fixture": plan.get("fixture"), "turns": [], "owner_events": []}
    for e in entries:
        st = state[e["chat"]]
        record["turns"].append({
            "id": e["id"], "party": e["party"], "chat": e["chat"], "sent": e["text"],
            "expected": e.get("expected"), "reminder": reminders[e["chat"]],
            "replies": [{"t": m.get("sent_at"), "source": m.get("source"),
                         "sender": m.get("sender_name"), "text": m.get("text"),
                         "buttons": m.get("buttons"), "cta": m.get("cta"),
                         "media": m.get("media"), "media_kind": m.get("media_kind")}
                        for m in st["got"]],
            "silent": not st["got"],
        })
    try:
        record["owner_events"] = [{"t": m.get("sent_at"), "text": m.get("text")}
                                  for m in (c.zochief(sid) or []) if m["id"] not in owner_base]
    except Exception as ex:
        record["owner_events"] = [{"error": str(ex)}]

    jp = os.path.join(RUNS, f"eval-{stamp}-{plan.get('label', 'run')}.json")
    json.dump(record, open(jp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    md = [f"# Seed run {stamp} — {plan.get('label', '')}", "",
          f"Seller `{sid}` · {len(entries)} seeds · timeout {a.timeout}s", "",
          "| id | party | sent | replies | first reply |", "|---|---|---|---|---|"]
    for t in record["turns"]:
        first = (t["replies"][0]["text"][:90] if t["replies"] else "**silent**")
        md.append(f"| {t['id']} | {t['party']} | {t['sent']} | {len(t['replies'])} | {first} |")
    mp = os.path.join(RUNS, f"eval-{stamp}-{plan.get('label', 'run')}.md")
    open(mp, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(f"\nwrote {jp}\nwrote {mp}")


if __name__ == "__main__":
    main()
