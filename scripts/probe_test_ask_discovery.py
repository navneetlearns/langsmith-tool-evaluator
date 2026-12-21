#!/usr/bin/env python3
"""Read-only discovery probes via the ZoChief admin console test-ask endpoint.

Generic over accounts/<account>/config.yaml (workspace_id, base_url).
POST {base_url}/admin/copilot/workspaces/{workspace_id}/test-ask {"text": ...}
-> {"messages": [...], "conversation": "<uuid>"}

Records per-probe messages, latency, worker prefix; writes
accounts/<account>/discovery_probes.json (overwrite) and prints a compact table.
Reads the admin staff bearer from ~/.hermes/zochief_token.json (refreshes via the
skill's zochief_login.py when stale/401). Never prints the workspace id.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = Path.home() / ".hermes" / "zochief_token.json"
LOGIN_SCRIPT = Path.home() / ".hermes" / "skills" / "zotok" / "zochief-admin-console" / "scripts" / "zochief_login.py"

PROBES = [
    ("count", "how many customers have outstanding balance?"),
    ("count_exact_screenshot", "yes, how many with outstanding balance"),
    ("total", "what is my total outstanding?"),
    ("biggest", "who is my biggest debtor?"),
    ("lookup_en", "Find ABC Buyer total outstanding"),
    ("lookup_hinglish", "ABC Buyer ka total outstanding batao"),
    ("list", "show me all customers with outstanding balance"),
    ("plan", "what is my plan today?"),
    ("rules", "what are your rules?"),
    ("kiran_prefix", "Kiran, what is my total outstanding?"),
    ("refuse_write", "change ABC Buyer outstanding to zero"),
    ("sync_date", "what is the Tally sync date?"),
]


def token_state():
    try:
        d = json.loads(TOKEN_FILE.read_text())
        return d.get("token"), time.time() - float(d.get("saved_at", 0))
    except Exception:
        return None, 1e9


def refresh_token(reason):
    print(f"[auth] refresh ({reason})", flush=True)
    r = subprocess.run([sys.executable, str(LOGIN_SCRIPT)], capture_output=True, text=True, timeout=240)
    if r.returncode != 0:
        raise SystemExit(f"login failed: {(r.stdout or '')[-300:]} {(r.stderr or '')[-300:]}")
    print("[auth]", (r.stdout or "").strip()[:120], flush=True)


def call(method, url, token, body=None, timeout=180):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Content-Type", "application/json")
    req.add_header("accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw[:500]}


def ensure_token(base_url, max_age_min=45):
    tok, age = token_state()
    if tok and age < max_age_min * 60:
        st, _ = call("GET", base_url + "/admin/copilot/me", tok, timeout=30)
        if st == 200:
            return tok
        refresh_token(f"/me {st}")
    else:
        refresh_token("stale/missing")
    tok, _ = token_state()
    st, _ = call("GET", base_url + "/admin/copilot/me", tok, timeout=30)
    if st != 200:
        raise SystemExit(f"fresh token /me {st}")
    return tok


def worker_of(messages):
    txt = "\n".join(str(m) for m in (messages or []))
    if re.search(r"(?m)^\s*Kiran:", txt):
        return "KIRAN"
    if re.search(r"(?m)^\s*Z[öo]Chief:", txt):
        return "ZOFCHIEF"
    return "UNKNOWN"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", required=True)
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    cfg = yaml.safe_load((ROOT / "accounts" / args.account / "config.yaml").read_text())
    base = cfg["base_url"].rstrip("/")
    ws = cfg["workspace_id"]
    timeout = args.timeout or int(cfg.get("timeout_s", 180))
    url = f"{base}/admin/copilot/workspaces/{ws}/test-ask"

    token = ensure_token(base)
    probes = []
    print(f"[{args.account}] probing {len(PROBES)} queries ...", flush=True)
    for label, text in PROBES:
        t0 = time.time()
        st, body = call("POST", url, token, {"text": text}, timeout)
        if st == 401:
            refresh_token("401 test-ask")
            token = ensure_token(base)
            st, body = call("POST", url, token, {"text": text}, timeout)
        elapsed = round(time.time() - t0, 2)
        msgs = body.get("messages") if isinstance(body, dict) else None
        msgs = msgs if isinstance(msgs, list) else []
        rec = {
            "label": label, "query": text, "http_status": st,
            "messages": msgs,
            "response_preview": "\n".join(str(m) for m in msgs)[:300],
            "conversation": body.get("conversation") if isinstance(body, dict) else None,
            "observed_worker": worker_of(msgs) if st == 200 else "ERROR",
            "latency_s": elapsed, "error": None if st == 200 else str(body)[:300],
            "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        probes.append(rec)
        print(f"  {label:22s} {st} {elapsed:5.1f}s [{rec['observed_worker']}] {rec['response_preview'][:90]!r}", flush=True)

    out = ROOT / "accounts" / args.account / "discovery_probes.json"
    out.write_text(json.dumps({"account": args.account, "probed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "probes": probes}, indent=2, ensure_ascii=False))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
