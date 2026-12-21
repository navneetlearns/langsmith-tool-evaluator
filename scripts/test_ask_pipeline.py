#!/usr/bin/env python3
"""Kiran owner-chat eval runner via the ZoChief admin console test-ask endpoint.

Surface (verified 2026-12-18):
  POST {base_url}/admin/copilot/workspaces/{workspace_id}/test-ask {"text": query}
  Authorization: Bearer <admin staff token>   -> {"messages": [...], "conversation": "<uuid>"}

Single-shot, text-only, nothing sent to WhatsApp. Reads accounts/<account>/queries.xlsx
(Format A: Query | Expected Response | Remarks | Expected Worker | Expected Behavior).
Records incremental JSONL, versioned runs, --resume N, --only i,j with carry-over.

Auth = admin console OTP token (~1h). Cached at ~/.hermes/zochief_token.json (0600); refreshed
with the skill's zochief_login.py whenever stale/expired (never printed).
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = Path(os.path.expanduser("~/.hermes/zochief_token.json"))
LOGIN_SCRIPT = Path(os.path.expanduser(
    "~/.hermes/skills/zotok/zochief-admin-console/scripts/zochief_login.py"))
ERROR_TEXT_RE = re.compile(r"couldn't answer that just now|try again in a minute", re.I)


def load_config(account: str) -> dict:
    with open(ROOT / "accounts" / account / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def call(method: str, url: str, token: str, body: dict | None = None, timeout: int = 180):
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
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw": raw[:1000]}
        return e.code, parsed
    except urllib.error.URLError as e:
        return 599, {"error": f"URLError: {e}"}


def token_state() -> tuple[str | None, float]:
    try:
        d = json.loads(TOKEN_FILE.read_text())
        return d.get("token"), time.time() - float(d.get("saved_at", 0))
    except Exception:
        return None, 1e9


def refresh_token(reason: str) -> None:
    print(f"[auth] refreshing staff token ({reason})")
    r = subprocess.run([sys.executable, str(LOGIN_SCRIPT)], capture_output=True, text=True, timeout=240)
    if r.returncode != 0:
        raise SystemExit(f"admin login failed: {(r.stdout or '')[-300:]} {(r.stderr or '')[-300:]}")
    print("[auth]", (r.stdout or "").strip()[:200])


def ensure_token(base_url: str, max_age_min: int = 45) -> str:
    tok, age = token_state()
    if tok and age < max_age_min * 60:
        status, _ = call("GET", base_url.rstrip("/") + "/admin/copilot/me", tok, timeout=30)
        if status == 200:
            return tok
        refresh_token(f"/me returned {status}")
    else:
        refresh_token("missing or older than %d min" % max_age_min)
    tok, _ = token_state()
    status, body = call("GET", base_url.rstrip("/") + "/admin/copilot/me", tok, timeout=30)
    if status != 200:
        raise SystemExit(f"fresh token failed /me: {status} {str(body)[:200]}")
    return tok


def parse_xlsx(account: str) -> list[dict]:
    wb = openpyxl.load_workbook(ROOT / "accounts" / account / "queries.xlsx")
    ws = wb["Chat Queries"] if "Chat Queries" in wb.sheetnames else wb[wb.sheetnames[0]]
    queries, cat = [], "General"
    for idx in range(2, ws.max_row + 1):
        q = ws.cell(idx, 1).value
        if not q:
            continue
        is_bold = bool(ws.cell(idx, 1).font and ws.cell(idx, 1).font.bold)
        if is_bold:
            cat = str(q).strip()
            continue
        queries.append({
            "query": str(q).strip(),
            "category": cat,
            "expected_response": ws.cell(idx, 2).value,
            "remarks": ws.cell(idx, 3).value,
            "expected_worker": ws.cell(idx, 4).value,
            "expected_behavior": ws.cell(idx, 5).value,
        })
    wb.close()
    return queries


def next_version(runs_dir: Path) -> int:
    versions = []
    for f in runs_dir.glob("query_results_v*.jsonl"):
        try:
            versions.append(int(f.stem.split("_v")[1]))
        except Exception:
            pass
    return max(versions) + 1 if versions else 1


def update_manifest(runs_dir: Path, version: int, out_file: Path, records: list[dict]) -> None:
    mf = runs_dir / "manifest.json"
    manifest = json.loads(mf.read_text()) if mf.exists() else {"runs": []}
    ok = sum(1 for r in records if r.get("http_status") == 200 and not r.get("error"))
    lats = [r.get("latency_s", 0) for r in records if r.get("latency_s") is not None]
    manifest.setdefault("runs", []).append({
        "version": version,
        "file": out_file.name,
        "timestamp": dt.datetime.now().isoformat(),
        "total_queries": len(records),
        "success": ok,
        "failed": len(records) - ok,
        "avg_response_time_seconds": round(sum(lats) / len(lats), 2) if lats else 0,
        "empty_messages": sum(1 for r in records if r.get("empty_messages")),
        "error_text": sum(1 for r in records if r.get("error_text")),
    })
    mf.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))


def worker_of(messages: list[str]) -> str:
    text = "\n".join(messages or [])
    if text.startswith("Kiran:") or "Kiran:" in text[:20]:
        return "KIRAN"
    if text.startswith("ZöChief:") or "ZöChief:" in text[:20]:
        return "ZOFCHIEF"
    # test-ask messages carry no "Name:" prefix; answer footers read "_Sent by ZöChief_"
    if re.search(r"(?i)sent by\s+z[öo]chief", text):
        return "ZOFCHIEF"
    if re.search(r"(?i)sent by\s+kiran", text):
        return "KIRAN"
    return "UNKNOWN"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", default="kiran-hirafoods")
    ap.add_argument("--run", type=int, default=None)
    ap.add_argument("--resume", type=int, default=None)
    ap.add_argument("--only", default=None, help="comma-separated 1-based query indices")
    ap.add_argument("--pause", type=float, default=0.0, help="seconds to sleep between queries (default 0)")
    ap.add_argument("--recover-wait", type=float, default=0.0,
                    help="seconds to sleep after an HTTP 502 and retry that row once (default 0 = no retry)")
    args = ap.parse_args()
    account = args.account
    cfg = load_config(account)
    base_url = cfg["base_url"].rstrip("/")
    ws = cfg["workspace_id"]
    timeout = int(cfg.get("timeout_s", 180))
    url = f"{base_url}/admin/copilot/workspaces/{ws}/test-ask"

    all_q = parse_xlsx(account)
    indexed = list(enumerate(all_q, 1))
    if args.only:
        wanted = {int(x) for x in args.only.split(",") if x.strip()}
        indexed = [(i, q) for i, q in indexed if i in wanted]
    runs_dir = ROOT / "accounts" / account / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    version = args.run or next_version(runs_dir)
    out_file = runs_dir / f"query_results_v{version}.jsonl"

    # --only carry-over from previous run
    carried = {}
    if args.only:
        prev = sorted(runs_dir.glob("query_results_v*.jsonl"))
        if prev:
            for line in prev[-1].read_text().splitlines():
                try:
                    r = json.loads(line)
                    carried[r["query_index"]] = r
                except Exception:
                    pass
        for i, r in carried.items():
            if i not in {j for j, _ in indexed}:
                pass

    token = ensure_token(base_url)
    print(f"[{account}] {len(indexed)} queries -> v{version} ({out_file.name})")
    if args.only:
        print(f"[{account}] --only: q{' '.join(str(i) for i, _ in indexed)}")

    # file mode: resume/append if --resume, else fresh overwrite (keep carried rows for --only)
    records = []
    done = set()
    if args.resume and out_file.exists():
        for line in out_file.read_text().splitlines():
            try:
                r = json.loads(line)
                records.append(r)
                done.add(r["query_index"])
            except Exception:
                pass
    elif args.only and carried:
        # keep untouched carried rows out of execution; merge at end
        pass
    else:
        out_file.write_text("")

    def append(rec: dict):
        with out_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    for idx, qd in indexed:
        if idx in done:
            print(f"[{account}] q{idx} already in v{version}, skipping")
            continue
        attempt = 0
        prior_errors = []
        while True:
            attempt += 1
            started = dt.datetime.now(dt.timezone.utc).isoformat()
            t0 = time.time()
            status, body = call("POST", url, token, {"text": qd["query"]}, timeout)
            if status == 401 and attempt == 1:
                refresh_token("401 on test-ask")
                token = ensure_token(base_url)
                started = dt.datetime.now(dt.timezone.utc).isoformat()
                t0 = time.time()
                status, body = call("POST", url, token, {"text": qd["query"]}, timeout)
            elapsed = round(time.time() - t0, 2)
            ended = dt.datetime.now(dt.timezone.utc).isoformat()
            if status in (502, 599) and attempt == 1 and args.recover_wait > 0:
                prior_errors.append(f"attempt{attempt}: {status} after {elapsed}s")
                print(f"[{account}] q{idx} 502 after {elapsed}s; waiting {args.recover_wait}s and retrying once", flush=True)
                time.sleep(args.recover_wait)
                continue
            break
        messages = body.get("messages") if isinstance(body, dict) else None
        messages = messages if isinstance(messages, list) else []
        error = None
        if status != 200:
            err_obj = body.get("error") if isinstance(body, dict) else None
            error = (err_obj.get("message") if isinstance(err_obj, dict) else None) or str(body)[:500]
            conversation = None
        else:
            conversation = body.get("conversation")
        response = "\n\n".join(str(m) for m in messages).strip()
        rec = {
            "query_index": idx,
            "category": qd["category"],
            "query": qd["query"],
            "expected_response": qd["expected_response"],
            "remarks": qd["remarks"],
            "expected_worker": qd["expected_worker"],
            "expected_behavior": qd["expected_behavior"],
            "messages": messages,
            "response": response,
            "conversation_id": conversation,
            "observed_worker": worker_of(messages) if status == 200 else "ERROR",
            "empty_messages": status == 200 and len(messages) == 0,
            "error_text": bool(ERROR_TEXT_RE.search(response)),
            "latency_s": elapsed,
            "http_status": status,
            "error": error,
            "attempts": attempt,
            "prior_errors": prior_errors,
            "started_at": started,
            "ended_at": ended,
        }
        records.append(rec)
        append(rec)
        preview = (response or error or "")[:120].replace("\n", " ")
        print(f"q{idx:02d} {status} {elapsed:5.2f}s {preview}", flush=True)
        if args.pause and idx not in done:
            time.sleep(args.pause)

    # merge carried rows for --only (append unseen prior rows)
    if args.only and carried:
        present = {r["query_index"] for r in records}
        need_add = [r for i, r in sorted(carried.items()) if i not in present]
        if need_add:
            existing = out_file.read_text().splitlines() if out_file.exists() else []
            if not existing:
                for r in need_add:
                    append(r)
                    records.append(r)
            else:
                # rebuild ordered by query_index
                all_by_idx = {r["query_index"]: r for r in records}
                all_by_idx.update({r["query_index"]: r for r in need_add})
                ordered = [all_by_idx[i] for i in sorted(all_by_idx)]
                out_file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered))
                records = ordered

    records.sort(key=lambda r: r["query_index"])
    update_manifest(runs_dir, version, out_file, records)
    ok = sum(1 for r in records if r.get("http_status") == 200 and not r.get("error"))
    empt = sum(1 for r in records if r.get("empty_messages"))
    errt = sum(1 for r in records if r.get("error_text"))
    lats = sorted(r["latency_s"] for r in records if r.get("latency_s") is not None)
    p50 = lats[len(lats) // 2] if lats else 0
    print(f"\n[{account}] v{version} done: {len(records)} rows | ok={ok} errors={len(records)-ok} "
          f"| empty_messages={empt} error_text={errt} | p50={p50:.2f}s max={max(lats) if lats else 0:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
