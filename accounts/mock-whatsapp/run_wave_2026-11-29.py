#!/usr/bin/env python3
"""Wave runner for 29 Nov 2026 — ledger (5) + payment (20) seeds, 5 shops.

Waits for each debtor's reminder inside the 10:00-18:00 IST gate, injects the
seed 45 s later, captures every agent bubble (text/buttons/CTA/media), and
writes a crash-safe JSON + Markdown table.

  python3 run_wave_2026-11-29.py --plan runs/plan-2026-11-29.json
  python3 run_wave_2026-11-29.py --plan ... --dry        # detect, never send
  python3 run_wave_2026-11-29.py --plan ... --until 12:30

Durable launch (survives the session):
  systemd-run --user --unit=mockwa-wave-20261129 --collect \
    --working-directory=<account dir> \
    /usr/bin/python3 run_wave_2026-11-29.py --plan runs/plan-2026-11-29.json
"""
import argparse
import json
import os
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone

from mockwa import MockWA

IST = timezone(timedelta(hours=5, minutes=30))
HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "runs")
CONTROL_AT = (10, 5)      # inject zero-balance control even with no reminder
FALLBACK_AT = (10, 25)    # tap "Send reminders" if a shop produced no reminder
DEBTOR_DELAY = 45         # seconds after reminder before injecting
QUIET = 22                # seconds of silence before closing a chat
REPLY_TIMEOUT = 420       # max seconds listening after injection


def now_ist():
    return datetime.now(IST)


def at_ist(hh, mm):
    return now_ist().replace(hour=hh, minute=mm, second=0, microsecond=0)


class Runner:
    def __init__(self, plan, dry=False, until="12:30"):
        self.plan = plan
        self.dry = dry
        self.c = MockWA()
        self.entries = []
        self.sellers = {}
        self.owner_base = {}
        self.stop = now_ist().replace(hour=int(until[:2]), minute=int(until[3:]), second=0)
        self.stamp = now_ist().strftime("%Y%m%d-%H%M")
        self.record = {"started": now_ist().isoformat(), "label": plan["label"],
                       "entries": self.entries, "owner_events": {}, "notes": []}
        self.fallback_done = set()

    def log(self, msg):
        line = f"[{now_ist():%H:%M:%S}] {msg}"
        print(line, flush=True)

    def snapshot(self):
        for e in self.plan["entries"]:
            sid = e["seller"]
            if sid not in self.sellers:
                self.sellers[sid] = self.c.seller(sid)
                self.owner_base[sid] = {m["id"] for m in (self.c.zochief(sid) or [])}
            msgs = self.c.chat(sid, e["chat"]) or []
            e["_base"] = {m["id"] for m in msgs}
            e["_replies"] = []
            e["_reminder"] = None
            e["_inject_at"] = None
            # Late start: if the window already opened, the reminder is in the chat
            # before we took the base. Pick the newest agent-side reminder-shaped
            # message from the last 3 h (future sim timestamps are excluded).
            now_utc = datetime.now(timezone.utc)
            for m in msgs:
                at = m.get("sent_at")
                if not at:
                    continue
                try:
                    t = datetime.fromisoformat(at.replace("Z", "+00:00"))
                except ValueError:
                    continue
                age = (now_utc - t).total_seconds()
                text = (m.get("text") or "").lower()
                if (0 <= age <= 6 * 3600 and self.is_agent_side(e, m)
                        and ("aapka baaki payment" in text
                             or "your pending payment" in text)):
                    e["_reminder"] = {"text": m.get("text"), "at": at}
            if e["_reminder"]:
                e["_inject_at"] = time.time() + DEBTOR_DELAY
                self.log(f"late reminder {e['shop']}/{e['id']} {e['party'][:22]}: "
                         f"{(e['_reminder']['text'] or '')[:80]!r}")
            e["_inject_at"] = e["_inject_at"] or None
            e["_injected_at"] = None
            e["_last_reply"] = None
            e["_sent_next"] = False
            e["_done"] = False
            e["_error"] = None
            self.entries.append(e)

    def new_msgs(self, e):
        msgs = self.c.chat(e["seller"], e["chat"]) or []
        return [m for m in msgs if m["id"] not in e["_base"]]

    def is_agent_side(self, e, m):
        return (m.get("source") != "tester" and not m.get("mine")
                and m.get("sender_id") != e["sender"])

    def poll(self):
        for e in self.entries:
            if e["_done"]:
                continue
            sid = e["seller"]
            try:
                fresh = self.new_msgs(e)
            except Exception as ex:
                e["_error"] = str(ex)
                self.log(f"poll error {e['shop']}/{e['id']}: {ex}")
                continue

            # reminder phase
            if not e["_injected_at"]:
                agent = [m for m in fresh if self.is_agent_side(e, m)]
                if agent and not e["_reminder"]:
                    r = agent[0]
                    # the reminder is not a reply: mark it seen before the reply phase
                    for m in agent:
                        e["_base"].add(m["id"])
                    e["_reminder"] = {"text": r.get("text"), "at": r.get("sent_at")}
                    e["_inject_at"] = time.time() + DEBTOR_DELAY
                    self.log(f"reminder {e['shop']}/{e['id']} {e['party'][:22]}: "
                             f"{(r.get('text') or '')[:100]!r}")
                # control parties never get a reminder
                if (e.get("role") == "control" and not e["_inject_at"]
                        and now_ist() >= at_ist(*CONTROL_AT)):
                    e["_inject_at"] = time.time()
                if e["_inject_at"] and time.time() >= e["_inject_at"]:
                    if self.dry:
                        e["_injected_at"] = time.time()
                        e["_done"] = True
                        self.log(f"DRY inject {e['shop']}/{e['id']} {e['texts'][0]!r}")
                        continue
                    self.c.customer_send(sid, e["chat"], e["sender"], e["texts"][0])
                    e["_injected_at"] = time.time()
                    e["_last_reply"] = time.time()
                    self.log(f"INJECT {e['shop']}/{e['id']} {e['party'][:22]}: {e['texts'][0]!r}")
                    # add our own message to base so it is never read as a reply
                    e["_base"] |= {m["id"] for m in (self.c.chat(sid, e["chat"]) or [])
                                   if m.get("source") == "tester"}
                continue

            # reply phase
            got = [m for m in fresh if self.is_agent_side(e, m)]
            if got:
                for m in got:
                    e["_base"].add(m["id"])
                    e["_replies"].append({k: m.get(k) for k in
                                          ("sent_at", "source", "sender_name", "text",
                                           "buttons", "cta", "media", "media_kind")})
                    self.log(f"  reply {e['shop']}/{e['id']} "
                             f"{(m.get('text') or '')[:160]!r}")
                e["_last_reply"] = time.time()
                if len(e["texts"]) > 1 and not e["_sent_next"]:
                    e["_sent_next"] = True
                    if not self.dry:
                        time.sleep(8)
                        self.c.customer_send(sid, e["chat"], e["sender"], e["texts"][1])
                        e["_base"] |= {m["id"] for m in (self.c.chat(sid, e["chat"]) or [])
                                       if m.get("source") == "tester"}
                        self.log(f"  INJECT2 {e['shop']}/{e['id']}: {e['texts'][1]!r}")
                    e["_last_reply"] = time.time()

            elapsed = time.time() - e["_injected_at"]
            quiet = time.time() - (e["_last_reply"] or time.time())
            if e["_replies"] and quiet >= QUIET:
                e["_done"] = True
                self.log(f"DONE {e['shop']}/{e['id']} ({len(e['_replies'])} replies)")
            elif elapsed >= REPLY_TIMEOUT:
                e["_done"] = True
                self.log(f"TIMEOUT {e['shop']}/{e['id']} ({len(e['_replies'])} replies)")

    def fallback(self):
        """Inside the window, if a shop has no reminder at all, tap Send reminders."""
        if now_ist() < at_ist(*FALLBACK_AT):
            return
        for sid, base in self.owner_base.items():
            if sid in self.fallback_done:
                continue
            entries = [e for e in self.entries if e["seller"] == sid]
            if any(e["_reminder"] for e in entries):
                continue
            try:
                msgs = self.c.zochief(sid) or []
            except Exception as ex:
                self.log(f"fallback read error {sid}: {ex}")
                continue
            cards = [m for m in msgs if m.get("buttons")
                     and any(b.get("id") == "zochief:run:remind.debtors" for b in m["buttons"])]
            if not cards:
                self.fallback_done.add(sid)
                continue
            card = cards[-1]
            b = [x for x in card["buttons"] if x.get("id") == "zochief:run:remind.debtors"][0]
            try:
                self.c.owner_tap(sid, b["id"], b.get("title") or "Send reminders", card["id"])
                self.log(f"fallback: tapped Send reminders on {sid[:13]} "
                         f"({len(entries)} seeds waiting)")
                self.record["notes"].append({"fallback": sid, "at": now_ist().isoformat()})
            except Exception as ex:
                self.log(f"fallback tap error {sid}: {ex}")
            self.fallback_done.add(sid)

    def write(self):
        self.record["entries"] = [{k: v for k, v in e.items() if not k.startswith("_")} |
                                  {"reminder": e["_reminder"],
                                   "injected_at": (datetime.fromtimestamp(e["_injected_at"], IST).isoformat()
                                                   if e["_injected_at"] else None),
                                   "replies": e["_replies"]}
                                  for e in self.entries]
        for sid, base in self.owner_base.items():
            try:
                self.record["owner_events"][sid] = [
                    {"t": m.get("sent_at"), "text": m.get("text"),
                     "buttons": m.get("buttons")}
                    for m in (self.c.zochief(sid) or []) if m["id"] not in base]
            except Exception as ex:
                self.record["owner_events"][sid] = [{"error": str(ex)}]
        self.record["finished"] = now_ist().isoformat()
        jp = os.path.join(RUNS, f"eval-{self.stamp}-{self.plan['label']}.json")
        tmp = jp + ".tmp"
        json.dump(self.record, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        os.replace(tmp, jp)
        md = [f"# Wave {self.plan['label']} — {self.stamp} IST", "",
              f"{len(self.entries)} seeds · {len(self.sellers)} shops", "",
              "| shop | id | party | reminder | replies | first reply |",
              "|---|---|---|---|---|---|"]
        for e in self.entries:
            first = (e["_replies"][0]["text"][:90] if e["_replies"] else "**silent**").replace("|", "/")
            md.append(f"| {e['shop']} | {e['id']} | {e['party']} | "
                      f"{'yes' if e['_reminder'] else 'no'} | {len(e['_replies'])} | {first} |")
        open(os.path.join(RUNS, f"eval-{self.stamp}-{self.plan['label']}.md"), "w",
             encoding="utf-8").write("\n".join(md) + "\n")
        return jp

    def run(self):
        self.snapshot()
        self.log(f"start {now_ist():%Y-%m-%d %H:%M} IST · {len(self.entries)} seeds · "
                 f"{len(self.sellers)} shops · until {self.stop:%H:%M}")
        last_write = 0
        while now_ist() < self.stop:
            try:
                self.poll()
                self.fallback()
            except Exception:
                self.log("loop error:\n" + traceback.format_exc())
            if time.time() - last_write > 30:
                self.write()
                last_write = time.time()
            if all(e["_done"] for e in self.entries):
                break
            time.sleep(12)
        for e in self.entries:
            e["_done"] = True
        jp = self.write()
        self.log(f"wrote {jp}")
        done = sum(1 for e in self.entries if e["_replies"])
        silent = len(self.entries) - done
        self.log(f"seeds with replies: {done}/{len(self.entries)} · silent/unrun: {silent}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=os.path.join(RUNS, "plan-2026-11-29.json"))
    ap.add_argument("--until", default="12:30")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    plan = json.load(open(a.plan, encoding="utf-8"))
    Runner(plan, dry=a.dry, until=a.until).run()


if __name__ == "__main__":
    main()
