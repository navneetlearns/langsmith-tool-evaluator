#!/usr/bin/env python3
"""Track the copilot service without a manual pull.

Three signals, one digest:
  1. repo   — git fetch + commit/file delta for apps/copilot since the last seen SHA
  2. spec   — live OpenAPI vs the saved snapshot: added/removed paths, changed operations
  3. health — /hub/copilot/health status + latency

Stdlib only. Writes STATUS.md (latest), history/<stamp>.md (only when something
changed), state.json. Optional push: set WATCH_NTFY to an ntfy topic URL, e.g.
https://ntfy.sh/zochief-copilot-watch (or a self-hosted topic).

  python3 watch_copilot.py            # normal run
  python3 watch_copilot.py --dry      # print, write nothing
  python3 watch_copilot.py --since <sha>   # override the baseline once
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
STATUS = os.path.join(HERE, "STATUS.md")
HIST = os.path.join(HERE, "history")

REPO = os.environ.get("WATCH_REPO", "/mnt/f/zono/zono-monorepo")
BRANCH = os.environ.get("WATCH_BRANCH", "main")
TRACK = os.environ.get("WATCH_TRACK", "apps/copilot")
SPEC_URL = os.environ.get("WATCH_SPEC", "https://api.zotok.ai/hub/copilot/openapi.json")
HEALTH_URL = os.environ.get("WATCH_HEALTH", "https://api.zotok.ai/hub/copilot/health")
SPEC_FILE = os.path.join(HERE, "openapi-last.json")
NTFY = os.environ.get("WATCH_NTFY", "").strip()

# files whose change means the eval expectations may move
SENSITIVE = (
    "apps/copilot/app/actions/replies.py",
    "apps/copilot/app/actions/ledger.py",
    "apps/copilot/app/actions/kiran_agent.py",
    "apps/copilot/app/actions/payments.py",
    "apps/copilot/app/actions/report.py",
    "apps/copilot/app/actions/gate.py",
    "apps/copilot/app/mock_whatsapp.py",
    "apps/copilot/scripts/evals/",
    "apps/copilot/tests/integration/test_replies_mysql.py",
    "apps/copilot/tests/unit/test_payments.py",
    "apps/copilot/docs/employees/",
)


def sh(args, timeout=120):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {}


def save_state(s):
    json.dump(s, open(STATE, "w", encoding="utf-8"), indent=1)


def http(url, timeout=20):
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "copilot-watch/1"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return {"ok": True, "status": r.status, "ms": int((time.time() - t0) * 1000),
                    "bytes": len(body), "body": body}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "ms": int((time.time() - t0) * 1000), "error": str(e)}
    except Exception as e:
        return {"ok": False, "status": None, "ms": int((time.time() - t0) * 1000), "error": str(e)}


def repo_slug():
    """owner/repo from origin, https or ssh form."""
    url = sh(["git", "-C", REPO, "remote", "get-url", "origin"]).stdout.strip()
    if not url:
        return None
    url = url.rstrip("/").removesuffix(".git")
    if url.startswith("git@"):
        return url.split(":", 1)[-1]
    for host in ("github.com/", "gitlab.com/"):
        if host in url:
            return url.split(host, 1)[-1]
    return None


def gh_api(path, paginate=False, max_pages=5):
    """Read-only GitHub API through the user's existing gh auth."""
    if not shutil.which("gh"):
        return None
    out = []
    for page in range(1, max_pages + 1):
        sep = "&" if "?" in path else "?"
        r = sh(["gh", "api", f"{path}{sep}per_page=100&page={page}" if paginate else path], timeout=120)
        if r.returncode != 0:
            return None
        try:
            got = json.loads(r.stdout)
        except Exception:
            return None
        if not paginate:
            return got
        if not got:
            break
        out.extend(got)
        if len(got) < 100:
            break
    return out


def git_delta(base):
    """New commits under TRACK since `base`, without needing a local pull.

    Order: GitHub API through gh (works while the local clone is stale), then a
    plain git fetch as fallback. File changes come from the compare API.
    """
    slug = repo_slug()
    note = None
    head = None
    commits = []
    files = []

    api_ok = False
    if slug:
        latest = gh_api(f"repos/{slug}/commits?sha={BRANCH}&per_page=1")
        if latest:
            api_ok = True
            head = latest[0]["sha"]
            if base and base != head:
                cmp_ = gh_api(f"repos/{slug}/compare/{base}...{head}")
                if cmp_:
                    files = [f'{f.get("status", "?")}\t{f["filename"]}'
                             for f in cmp_.get("files", []) if f["filename"].startswith(TRACK)]
                # exact, path-filtered list when the local clone already has both ends
                have_both = all(sh(["git", "-C", REPO, "cat-file", "-e", f"{s}^{{commit}}"]).returncode == 0
                                for s in (base, head))
                if have_both:
                    log = sh(["git", "-C", REPO, "log", "--format=%h\t%ad\t%s", "--date=short",
                              f"{base}..{head}", "--", TRACK])
                    commits = [l for l in log.stdout.splitlines() if l.strip()]
                elif cmp_:
                    commits = [f'{(c.get("sha") or "")[:10]}\t'
                               f'{(c.get("commit", {}).get("author", {}).get("date") or "")[:10]}\t'
                               f'{((c.get("commit", {}).get("message") or "").splitlines() or [""])[0]}'
                               for c in cmp_.get("commits", [])]
                    note = note or "commit list from the compare API (not path-filtered)"
                elif not note:
                    note = "compare API failed; commit list only"
        else:
            note = "gh API unavailable for this repo; used local git"

    if not api_ok:
        fetch = sh(["git", "-C", REPO, "fetch", "--quiet", "origin", BRANCH], timeout=300)
        if fetch.returncode != 0:
            note = ((fetch.stderr or "").strip().splitlines() or ["fetch failed"])[-1][:200]
        head = sh(["git", "-C", REPO, "rev-parse", f"origin/{BRANCH}"]).stdout.strip() or \
            sh(["git", "-C", REPO, "rev-parse", "HEAD"]).stdout.strip()
        if base and head and base != head:
            log = sh(["git", "-C", REPO, "log", "--format=%h\t%ad\t%s", "--date=short",
                      f"{base}..{head}", "--", TRACK])
            commits = [l for l in log.stdout.splitlines() if l.strip()]
            stat = sh(["git", "-C", REPO, "diff", "--name-status", f"{base}..{head}", "--", TRACK])
            files = [l for l in stat.stdout.splitlines() if l.strip()]

    sensitive = []
    for f in files:
        path = f.split("\t")[-1]
        if any(path.startswith(p.rstrip("/")) for p in SENSITIVE):
            sensitive.append(path)
    return {"base": base, "head": head, "fetch_error": note, "api": api_ok,
            "commits": commits, "files": files, "sensitive": sensitive}


def op_hashes(spec):
    out = {}
    for path, ops in (spec.get("paths") or {}).items():
        for method, op in ops.items():
            if not isinstance(op, dict):
                continue
            blob = json.dumps(op, sort_keys=True, separators=(",", ":"))
            out[f"{method.upper()} {path}"] = hashlib.sha256(blob.encode()).hexdigest()[:12]
    return out


def spec_delta():
    got = http(SPEC_URL, timeout=45)
    if not got["ok"]:
        return {"ok": False, "error": got.get("error") or got.get("status")}
    try:
        new = json.loads(got["body"])
    except Exception as e:
        return {"ok": False, "error": f"not json: {e}"}
    old = None
    if os.path.exists(SPEC_FILE):
        try:
            old = json.load(open(SPEC_FILE, encoding="utf-8"))
        except Exception:
            old = None
    new_ops = op_hashes(new)
    d = {"ok": True, "paths": len(new.get("paths") or {}),
         "ops": len(new_ops), "info": new.get("info"), "raw": got["body"]}
    if old is None:
        d["first_run"] = True
        return d
    old_ops = op_hashes(old)
    d["added_paths"] = sorted(set(new_ops) - set(old_ops))
    d["removed_paths"] = sorted(set(old_ops) - set(new_ops))
    d["changed_ops"] = sorted(k for k in set(old_ops) & set(new_ops) if old_ops[k] != new_ops[k])
    d["changed"] = bool(d["added_paths"] or d["removed_paths"] or d["changed_ops"])
    return d


def write_spec(body):
    open(SPEC_FILE, "wb").write(body)


def render(now, g, s, h, changed):
    now = now.astimezone(IST)
    L = []
    L.append(f"# Copilot watch — {now:%d %b %Y %H:%M} IST")
    L.append("")
    L.append(f"Repo `{REPO}` · branch `{BRANCH}` · tracked `{TRACK}`")
    if g.get("fetch_error"):
        L.append(f"> fetch warning: {g['fetch_error']}")
    L.append("")
    L.append("## Repo")
    if not g["base"] or g["base"] == g["head"]:
        L.append(f"No new commits on `{BRANCH}` since `{(g['base'] or '')[:9]}`.")
    else:
        L.append(f"`{g['base'][:9]}` → `{(g['head'] or '')[:9]}` · "
                 f"**{len(g['commits'])} commit(s) under `{TRACK}`**, "
                 f"{len(g['files'])} file(s) changed.")
        if not g.get("api"):
            L.append("_read from the local clone (gh API unavailable)_")
        L.append("")
        for c in g["commits"][:40]:
            L.append(f"- {c}")
        if len(g["commits"]) > 40:
            L.append(f"- … {len(g['commits']) - 40} more")
        if g["sensitive"]:
            L.append("")
            L.append("**Eval-sensitive files touched:**")
            for f in sorted(set(g["sensitive"]))[:25]:
                L.append(f"- `{f}`")
    L.append("")
    L.append("## Live spec")
    if not s.get("ok"):
        L.append(f"Could not read the spec: {s.get('error')}")
    elif s.get("first_run"):
        L.append(f"First snapshot: {s['paths']} paths, {s['ops']} operations.")
    else:
        L.append(f"{s['paths']} paths · {s['ops']} operations · "
                 f"{len(s['added_paths'])} added · {len(s['removed_paths'])} removed · "
                 f"{len(s['changed_ops'])} changed")
        for p in s["added_paths"][:20]:
            L.append(f"- **+** `{p}`")
        for p in s["removed_paths"][:20]:
            L.append(f"- **−** `{p}`")
        for p in s["changed_ops"][:20]:
            L.append(f"- **~** `{p}`")
    L.append("")
    L.append("## Health")
    L.append(f"`{HEALTH_URL}` → {h.get('status')} in {h.get('ms')} ms"
             + ("" if h.get("ok") else f" ({h.get('error')})"))
    L.append("")
    L.append("---")
    L.append("Changed: " + ("**yes**" if changed else "no"))
    return "\n".join(L) + "\n"


def push(text, changed):
    if not NTFY or not changed:
        return
    try:
        req = urllib.request.Request(NTFY.rstrip("/"), data=text.encode(), method="POST",
                                     headers={"Title": "Copilot service changed", "Tags": "wrench"})
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:
        print(f"ntfy push failed: {e}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--since")
    a = ap.parse_args()

    st = load_state()
    base = a.since or st.get("last_sha")
    g = git_delta(base)
    s = spec_delta()
    h = http(HEALTH_URL, timeout=15)
    now = datetime.now(timezone.utc)
    changed = bool(g["commits"]) or bool(s.get("changed")) or bool(s.get("first_run"))
    text = render(now, g, s, h, changed)

    if a.dry:
        print(text)
        return 0

    ist = now.astimezone(IST)
    open(STATUS, "w", encoding="utf-8").write(text)     # latest state, always
    if changed:
        os.makedirs(HIST, exist_ok=True)
        open(os.path.join(HIST, f"{ist:%Y%m%d-%H%M}.md"), "w", encoding="utf-8").write(text)
    try:
        if s.get("ok") and s.get("raw"):
            write_spec(s["raw"])
    except Exception as e:
        print(f"spec snapshot not saved: {e}", file=sys.stderr)

    st.update({"last_sha": g["head"] or g["base"], "checked_at": now.isoformat(),
               "health": h.get("status"), "spec_paths": s.get("paths"),
               "spec_ops": s.get("ops")})
    save_state(st)
    push(text, changed)
    print(("CHANGED " if changed else "no-change ") +
          f"{len(g['commits'])} commits, spec {s.get('paths')} paths, health {h.get('status')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
