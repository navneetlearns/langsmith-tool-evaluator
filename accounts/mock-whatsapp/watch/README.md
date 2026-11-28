# Copilot watch — no more manual pulls

Tracks the copilot service on three signals and writes one digest, so a fresh pull and a
manual "what changed?" are no longer needed before an eval.

| signal | source | catches |
|---|---|---|
| repo | GitHub API through the existing `gh` auth (`repos/nitinmp/zono-monorepo`) | new commits under `apps/copilot`, files changed, and which of them are eval-sensitive (`replies.py`, `ledger.py`, `kiran_agent.py`, `payments.py`, `report.py`, `scripts/evals/`, the reply tests) |
| spec | `GET https://api.zotok.ai/hub/copilot/openapi.json` | paths/operations added, removed or changed against the saved snapshot |
| health | `GET https://api.zotok.ai/hub/copilot/health` | status + latency |

Reads the GitHub API, not the local clone, so it works while `/mnt/f/zono/zono-monorepo`
is stale and does not need credentials for `git fetch` (the HTTPS remote's credential
helper points at a `/tmp` file that does not survive). If `gh` is unavailable it falls
back to `git fetch`.

## Run

```bash
cd ~/AgentWork/eval-dashboard/accounts/mock-whatsapp/watch
python3 watch_copilot.py            # normal; writes STATUS.md always, history/ on change
python3 watch_copilot.py --dry      # print only
python3 watch_copilot.py --since <sha>   # one-off baseline override
```

Outputs:

- `STATUS.md` — latest digest (repo delta, spec delta, health)
- `history/<YYYYmmdd-HHMM>.md` — one file per change
- `openapi-last.json` — snapshot used for the next diff
- `state.json` — last seen SHA, last check, health, path/op counts

## Scheduled

- **System cron** (active): `7 */6 * * *` → `~/.hermes/scripts/copilot_watch.sh`.
  Wrapper is silent when nothing changed; log at `watch/cron.log`.
- **Hermes job** `2d4c18c6ae24` (`copilot-watch`, every 6h, `no_agent`, deliver local).
  Saved but **inactive until the Hermes gateway is running** (`hermes gateway start`).
  Once the gateway runs, switch its `deliver` to `telegram`/`all` to get the digest in chat.

Phone push without Hermes: put `WATCH_NTFY=https://<your-ntfy-host>/<topic>` in
`watch/.env`; the wrapper sources it. Use a self-hosted ntfy or a hard-to-guess topic —
commit subjects are internal.

## Open-source tools worth adding

Grounded on the projects' own repos/docs, Nov 2026.

| tool | licence | what it adds | when to add |
|---|---|---|---|
| [oasdiff](https://github.com/oasdiff/oasdiff) | Apache-2.0 | semantic OpenAPI diff: `breaking`, `changelog`, `diff`, `summary`; compares files, URLs, **git revisions** | when route-level breaking changes must be classified, not just listed. `go install github.com/oasdiff/oasdiff@latest`, then `oasdiff changelog old.json new.json` |
| [openapi-changes](https://github.com/pb33f/openapi-changes) | Apache-2.0 | TUI + offline HTML/markdown/JSON report, walks git history of a spec | when you want a shareable "what changed in the API" report |
| [changedetection.io](https://github.com/dgtlmoon/changedetection.io) | Apache-2.0 | self-hosted UI watcher, JSON/RSS/PDF diffs, ~170 notification services via Apprise, REST + MCP | if you want a dashboard instead of cron, or want to watch pages without an API (e.g. the mock UI, docs) |
| [Gatus](https://github.com/TwiN/gatus) | Apache-2.0 | health dashboard: HTTP/TCP/ICMP/DNS, conditions on status/body/latency/cert, alerting | when uptime history and alert thresholds matter, not just one health ping |
| [ntfy](https://github.com/binwiederhier/ntfy) | Apache-2.0 / GPLv2 | push to phone/desktop via PUT/POST, self-hostable | the cheapest way to get the digest off the machine |

Zero-infra alternative for repo watching: GitHub serves a per-path Atom feed —
`https://github.com/nitinmp/zono-monorepo/commits/main/apps/copilot.atom` — which any RSS
reader or changedetection.io can consume without auth.

## What it cannot tell you

1. **Deploy lag.** A commit being on `main` does not mean it is live. The spec diff only
   moves when a deployment exposes new routes; internal changes (like the ledger PDF) are
   invisible there. Confirm with a behavioural probe before scoring.
2. **Semantic code change.** It reports files and commit subjects, not whether
   `outcome()` or `_tools()` changed meaning. That is what `--since` + a look at the
   sensitive-file list is for.
3. **Mock vs prod flags.** `ACTIONS_REPLY_THANKS`, `ACTIONS_LEDGER_PDF` and friends are
   env config, not code. The watcher cannot see them; a probe like the 10:00 wave can.
