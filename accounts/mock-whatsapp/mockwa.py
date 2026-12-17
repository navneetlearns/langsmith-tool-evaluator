#!/usr/bin/env python3
"""Client for the ZoChief mock-WhatsApp surface.

Endpoints discovered in the UI bundle (/hub/copilot/mock-whatsapp/ui):
  GET    /sellers
  POST   /sellers                        {business_type,sells,name,city,groups,dms,
                                          members_per_group,days,languages,seed}
  GET    /sellers/{id}                   {seller,people,chats}
  PUT    /sellers/{id}/tally             {rows:[{id,owes_rupees,oldest_bill}]}
  POST   /sellers/{id}/groups            {name,members,staff}
  GET    /sellers/{id}/chats/{chat}/messages
  POST   /sellers/{id}/chats/{chat}/messages   {sender_id,text,quoted_id}
  POST   /sellers/{id}/chats/{chat}/more {instruction,lines}
  GET    /sellers/{id}/zochief
  POST   /sellers/{id}/zochief           {type,text[,reply_to]} or button_reply/list_reply
Auth: headers X-Mock-WhatsApp-Key + X-Tester (both from the UI login).

CLI:
  python3 mockwa.py sellers
  python3 mockwa.py show <seller>
  python3 mockwa.py tally <seller> <json-rows>
  python3 mockwa.py owner <seller> <text>
  python3 mockwa.py wait-owner <seller> [seconds]
  python3 mockwa.py cust <seller> <chat> <sender_id> <text>
  python3 mockwa.py wait-chat <seller> <chat> [seconds]
  python3 mockwa.py tap <seller> <button_id> <title> <reply_to>
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

BASE = os.environ.get("MOCKWA_BASE", "https://api.zotok.ai/hub/copilot/mock-whatsapp")


def _load_env():
    """Read .env next to this file (gitignored) so the key is never committed."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    try:
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except FileNotFoundError:
        pass


_load_env()

KEY = os.environ.get("MOCKWA_KEY", "")
TESTER = os.environ.get("MOCKWA_TESTER", "hermes")


class MockWA:
    def __init__(self, base=BASE, key=KEY, tester=TESTER):
        self.base, self.key, self.tester = base.rstrip("/"), key, tester

    def _req(self, method, path, body=None, timeout=90):
        if not self.key:
            raise RuntimeError("MOCKWA_KEY is not set; put it in "
                               "accounts/mock-whatsapp/.env (see .env.example)")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("X-Mock-WhatsApp-Key", self.key)
        req.add_header("X-Tester", self.tester)
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode()
                return json.loads(raw) if raw.strip() else None
        except urllib.error.HTTPError as e:
            detail = e.read().decode()[:500]
            raise RuntimeError(f"{method} {path} -> {e.code}: {detail}") from None

    # ---- sellers -------------------------------------------------------
    def sellers(self):
        return self._req("GET", "/sellers")

    def seller(self, sid):
        return self._req("GET", f"/sellers/{sid}")

    def create_seller(self, **body):
        return self._req("POST", "/sellers", body)

    def wait_ready(self, sid, timeout=900, poll=10):
        t0 = time.time()
        while time.time() - t0 < timeout:
            d = self.seller(sid)
            st = d["seller"]["status"]
            if st == "ready":
                return d
            if st == "failed":
                raise RuntimeError(f"seller generation failed: {d['seller'].get('error')}")
            time.sleep(poll)
        raise TimeoutError(f"seller {sid} not ready after {timeout}s")

    # ---- ledger --------------------------------------------------------
    def set_tally(self, sid, rows):
        """rows: [{id, owes_rupees, oldest_bill(YYYY-MM-DD|null)}]"""
        return self._req("PUT", f"/sellers/{sid}/tally", {"rows": rows})

    # ---- owner chat (ZochChief) ---------------------------------------
    def zochief(self, sid):
        return self._req("GET", f"/sellers/{sid}/zochief")

    def owner_send(self, sid, text, reply_to=None):
        body = {"type": "text", "text": text}
        if reply_to:
            body["reply_to"] = reply_to
        return self._req("POST", f"/sellers/{sid}/zochief", body)

    def owner_tap(self, sid, btn_id, title, reply_to):
        return self._req("POST", f"/sellers/{sid}/zochief",
                         {"type": "button_reply", "id": btn_id, "title": title, "reply_to": reply_to})

    def owner_pick(self, sid, row_id, title, reply_to):
        return self._req("POST", f"/sellers/{sid}/zochief",
                         {"type": "list_reply", "id": row_id, "title": title, "reply_to": reply_to})

    # ---- customer chats -------------------------------------------------
    def chat(self, sid, chat_id):
        return self._req("GET", f"/sellers/{sid}/chats/{chat_id}/messages")

    def customer_send(self, sid, chat_id, sender_id, text, quoted_id=None,
                      image_b64=None, image_type="image/jpeg"):
        body = {"sender_id": sender_id, "text": text or "", "quoted_id": quoted_id}
        if image_b64:
            body["image_b64"] = image_b64
            body["image_type"] = image_type
        return self._req("POST", f"/sellers/{sid}/chats/{chat_id}/messages", body)

    # ---- QA test controls (mock sellers only) --------------------------
    def test_controls(self, sid):
        return self._req("GET", f"/sellers/{sid}/test-controls")

    def set_test_controls(self, sid, patch):
        return self._req("PUT", f"/sellers/{sid}/test-controls", patch)

    def send_now(self, sid):
        return self._req("POST", f"/sellers/{sid}/send-now")

    def queue(self, sid):
        return self._req("GET", f"/sellers/{sid}/queue")

    # ---- collected payments -------------------------------------------
    def payments(self, sid):
        return self._req("GET", f"/sellers/{sid}/payments")

    def payment_answer(self, sid, message_id, answer):
        return self._req("POST", f"/sellers/{sid}/payments/{message_id}/{answer}")

    def collected(self, sid):
        return self._req("GET", f"/sellers/{sid}/collected")

    # ---- waiting ---------------------------------------------------------
    def wait_owner(self, sid, seen_ids=(), quiet=4.0, timeout=180):
        """Return new non-mine messages, waiting until quiet for `quiet` seconds."""
        t0, last_new, out = time.time(), time.time(), []
        seen = set(seen_ids)
        while time.time() - t0 < timeout:
            msgs = self.zochief(sid) or []
            new = [m for m in msgs if m.get("id") not in seen and not m.get("mine")]
            if new:
                out.extend(new)
                seen.update(m["id"] for m in new)
                last_new = time.time()
            elif out and time.time() - last_new >= quiet:
                return out
            elif not out and time.time() - t0 > timeout:
                break
            time.sleep(1.5)
        return out

    def wait_chat(self, sid, chat_id, seen_ids=(), quiet=4.0, timeout=180):
        t0, last_new, out = time.time(), time.time(), []
        seen = set(seen_ids)
        while time.time() - t0 < timeout:
            msgs = self.chat(sid, chat_id) or []
            new = [m for m in msgs if m.get("id") not in seen and m.get("source") != "tester"]
            if new:
                out.extend(new)
                seen.update(m["id"] for m in new)
                last_new = time.time()
            elif out and time.time() - last_new >= quiet:
                return out
            time.sleep(1.5)
        return out


def _print_msgs(msgs, people=None):
    for m in msgs:
        who = (people or {}).get(m.get("sender_id"), m.get("sender_name", ""))
        tag = "MINE" if m.get("mine") else ("BOT " if m.get("source") != "tester" else "TEST")
        print(f'[{tag}] {m.get("sent_at", "")[:19]} {str(who)[:20]:20} {m.get("text", "")}')
        if m.get("buttons"):
            print("   buttons:", [(b.get("id"), b.get("title")) for b in m["buttons"]])
        if m.get("list"):
            print("   list:", m["list"].get("button"),
                  [(r.get("id"), r.get("title")) for s in m["list"].get("sections", []) for r in s.get("rows", [])])


def main():
    c = MockWA()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "sellers"
    if cmd == "sellers":
        for s in c.sellers():
            print(s["id"], s["status"], f'{s["customers"]}c/{s["chats"]}ch', s["name"], "|", s["created_by"], s["created_at"][:16])
    elif cmd == "show":
        d = c.seller(sys.argv[2])
        print(json.dumps(d["seller"], indent=1))
        ppl = {p["id"]: p for p in d["people"]}
        for p in d["people"]:
            o = p.get("owes_paise")
            print(f'  {p["kind"]:8} {(p.get("business_name") or p["name"])[:36]:36} '
                  f'owes={(o/100 if o else 0):>12,.2f} bill={p.get("oldest_bill")} lang={p.get("language")} id={p["id"]}')
        for ch in d["chats"]:
            print(f'  CHAT {ch["kind"]:5} {ch["name"][:34]:34} {ch["id"]} msgs={ch.get("messages")}')
    elif cmd == "tally":
        print(c.set_tally(sys.argv[2], json.loads(sys.argv[3])))
    elif cmd == "owner":
        c.owner_send(sys.argv[2], sys.argv[3])
        _print_msgs(c.wait_owner(sys.argv[2]))
    elif cmd == "wait-owner":
        _print_msgs(c.wait_owner(sys.argv[2], timeout=int(sys.argv[3]) if len(sys.argv) > 3 else 180))
    elif cmd == "cust":
        c.customer_send(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
        _print_msgs(c.wait_chat(sys.argv[2], sys.argv[3]))
    elif cmd == "wait-chat":
        _print_msgs(c.wait_chat(sys.argv[2], sys.argv[3], timeout=int(sys.argv[4]) if len(sys.argv) > 4 else 180))
    elif cmd == "tap":
        c.owner_tap(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
        _print_msgs(c.wait_owner(sys.argv[2]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
