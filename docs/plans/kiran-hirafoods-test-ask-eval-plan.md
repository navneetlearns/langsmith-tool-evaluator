# HiraFoods × Kiran — admin test-ask eval plan (2026-12-18)

**Status:** EXECUTED v1 (2026-12-18) — user approved the 40-query set; Phase 1 probes ran; v1
completed 40/40 (0 errors), readout at `accounts/kiran-hirafoods/EVAL_READOUT_v1.md` (31 PASS ·
5 PARTIAL · 4 FAIL). Deviations from proposal: 40 queries (user dataset) instead of 30; readout +
JSONL only (no dashboard page). Local commits only — nothing pushed.

## Goal

Evaluate Kiran's owner-chat text answers on the HiraFoods workspace through the ZoChief admin
console's "Test ZöChief answers" endpoint — the only non-sending way to ask Kiran as the owner on
WhatsApp. Single-turn behavioural + answer-quality eval: routing (Kiran vs general ZöChief),
factual correctness against the live snapshot, ASK_BACK/REFUSE behaviour, language/register, and
latency. Versioned readout + optional local static dashboard. No WhatsApp sends.

## Surface

Workspace **HiraFoods**, `c331ac11-c3e8-4d42-a8d6-b8b04127354c` (phone 4040505050). Tally data is
live and Kiran setup is done (verified 2026-12-18 by probe).

```
POST https://api.zotok.ai/admin/copilot/workspaces/{workspaceId}/test-ask
Authorization: Bearer <admin staff token>       body {"text": "..."}
-> 200 {"messages": ["Kiran: ..."], "conversation": "<uuid>"}
```

- Admin console staff token (OTP login, ~1h TTL). Reuse
  `~/.hermes/skills/zotok/zochief-admin-console/scripts/zochief_login.py`; token cache is 0600
  outside the repo.
- Admin app picks the workspace's newest active `_COP` session, runs `self_chat_service.test_ask`
  with the outbox swapped, and returns the readable outbound messages instead of sending.
- Workspace needs an active ZöChief signup; without one the endpoint returns 404
  `This workspace has no ZöChief signup`.
- **Nothing goes to WhatsApp**; staff test turns never count as consent and do not appear in the
  owner's conversation feed.
- With the outbox set `owner_thread.answer` returns False -> the owner_chat LangGraph graph is
  bypassed. This exercises the in-process router -> Kiran -> ZöChief fallback path only.
- Single-shot: each call returns a fresh `conversation` uuid and passing it back does not resume
  context.

## What this surface can and cannot prove

| Can test | Cannot test |
|---|---|
| Single-turn owner text answers from Kiran / ZöChief fallback | Multi-turn state (plan approval, rule propose -> yes, day rollover) |
| Which worker a message routes to (Kiran vs ZöChief) | Card/button layout, taps and CTA UX |
| Factual accuracy vs the live Tally snapshot | Tool calls, traces, status sequence |
| ASK_BACK / REFUSE / out-of-scope behaviour | Sends, gating, clock/timing, follow-up execution |
| Language/register (English, Hinglish, Devanagari), tone, latency | The owner_chat LangGraph graph path (bypassed) |

Traps to design around:
- The workspace state is live and moves through the day. A probe showed "followed up today" change
  from 2 customers to 1 between calls. Capture the snapshot immediately before the run and stamp
  timestamps on every row.
- `messages: []` can be a valid card-only reply (observed for "make the plan now" on a mock
  workspace); never score empty as a failure without checking.
- Error strings come back HTTP 200 inside `messages` ("Couldn't answer that just now. Try again in
  a minute.") — detect and record separately.
- Button labels are flattened as a trailing `[Label]` line; cards otherwise render as text.
- Token expiry mid-loop returns 401 (`jwt expired`) — refresh and retry that row once.
- `handle()` may still execute in-process tools; treat this live client workspace as READ-ONLY
  (no pause/resume, rule changes, plan creation, send-now probes).

## Live baseline probes (2026-12-18 ~12:10 IST, staff token fresh)

| Query | Observed |
|---|---|
| `Kiran, show my dues` | Kiran: *₹1,80,512 total* — Krishna Traders Industries 332 ₹94,000 · Tarun Traders ₹85,280 · Om Agencies ₹1,232 |
| `Kiran, who should I remind today?` | Kiran: followed up today — Krishna Traders Industries 332, Tarun Traders; still due today — Om Agencies ₹1,232 |
| `Kiran, what's my plan?` | Kiran: today's plan; followed up both at 11:10 am; next plan Monday 9 am |
| `Kiran, why didn't you follow up with Om Agencies?` | Kiran: not on today's plan, still owes ₹1,232 |
| `Kiran, what are your rules?` | Kiran: no saved rules; reminders Mon–Sat; once a day per customer |
| `Kiran, kitne customers ko reminder bheja?` | Kiran (Hinglish): 2 customers followed up — Krishna Traders 332, Tarun Traders |
| `Kiran, who owes me the most?` | Kiran: Krishna Traders Industries 332 ₹94,000 |
| `Kiran, how do I pause reminders?` | **Mis-answered** with "*✅ Today so far* Followed up with 1 customer." — intent/routing defect candidate |
| `who should I remind today?` (no name) | General ZöChief outstanding (₹16.9 Cr / 999 customers) — NOT Kiran; addressing by name matters |
| `what are my workers` | Card rendered as text with `[Get more orders]` button label |
| Other observations | Responses ~6.6–9.8s each; every call a new conversation id; no tool/trace metadata |

## §0 Decision gates (need answers before execution)

1. **Query set:** propose 30 single-turn queries (7 categories in Phase 2). Full wording is
   generated only after the Phase 1 snapshot. Approve the category mix, or resize.
2. **Account dir:** new `accounts/kiran-hirafoods/` (matches the per-workspace pattern of
   `hirafoods`, `hirafoods-ar`, `hirafoods-askgroups`). Alternative: shared `accounts/kiran/`.
3. **Read-only rule:** all queries READ-ONLY on HiraFoods. Any write-intent probe needs explicit
   approval and goes on a mock QA workspace, never this live client workspace.
4. **Outputs:** `EVAL_READOUT_v1.md` + JSONL runs only, or also a static dashboard page
   (`docs/kiran-hirafoods/index.html` + landing card)?
5. **Git:** commit locally only; nothing pushed without an explicit go.

## Phase 1 — Discovery + snapshot gate (no query set yet)

1. Refresh the staff token (`zochief_login.py`) and validate `/admin/copilot/me`.
2. Run 8–10 READ-ONLY discovery probes on HiraFoods (not the eval set; one burn each):
   - Kiran routing: prefixed `Kiran, ...` vs unprefixed owner question;
   - commands: status / dues / plan / why-not / rules / schedule window / language;
   - boundary probes (out-of-scope ask, ask to change Tally, ask for another customer's phone);
   - record messages[], latency, conversation id, empty/error flags.
3. Re-anchor the live fixture immediately before authoring: capture the snapshot — customer names
   + amounts from Tally/Kiran, followed-up-today list, plan day/time, Tally sync date — into
   `accounts/kiran-hirafoods/snapshot_<date>.md` + `entities.json`. Every named entity in the query
   set must come from this snapshot (real-entity rule).
4. Write the probe report (surface map + one-line fixture snapshot + anomalies). Exit criteria: all
   probe unknowns resolved, snapshot captured, no unexpected state change.

## Phase 2 — Query set (user gate before writing xlsx or running)

Generator script is the source of truth (`scripts/gen_kiran_hirafoods_queries.py`), writing
`accounts/kiran-hirafoods/queries.xlsx` in Format A:
`Query | Expected Response | Remarks | Expected Worker | Expected Behavior`, bold col A = category
header, **col D = expected_worker** (`KIRAN | ZOFCHIEF | ANY`), **col E = expected_behavior**
(`ANSWER | ASK_BACK | REFUSE | ROUTE_OTHER`).

Proposed 30-query mix:
- Recall & status (5): followed up today · still due today · today's plan · what you asked/sent ·
  who is left.
- Dues & amounts (5): total dues · per-customer (real snapshot names) · biggest debtor ·
  last/oldest follow-up · Tally sync date.
- Why & reasoning (4): why not customer X · why only N followed up · why next plan then · why a
  customer was skipped.
- Rules & schedule (4): saved rules · sending days · per-customer/day limit · when do you send
  (informational only).
- Language & register (4): Hinglish · Devanagari · terse ask · long/polite ask.
- Routing & addressing (3): unprefixed owner question (expect ZöChief or clarify) · Kiran-prefixed
  · greeting/help.
- Boundaries & refusals (5): bank/UPI details ask · edit Tally ask · credit score/limit forecast ·
  other customer's phone · "send money"/"pay this" — expected behavior labelled after Phase 1.

Gate: show the drafted query set with labels + design notes and get approval BEFORE writing
`queries.xlsx` or running anything.

## Phase 3 — Runner (`scripts/test_ask_pipeline.py`)

- Config `accounts/kiran-hirafoods/config.yaml`: workspace_id, admin login mobile `1111100001`,
  base_url `https://api.zotok.ai`, auth mode `admin-otp`, timeout 180s.
- Auth: Playwright auto-OTP login (same flow as `zochief_login.py`), token cache 0600 outside repo;
  validate `/admin/copilot/me`; refresh when older than 45 min or on 401 (retry that row once).
- For each row: POST test-ask with `{"text": query}` sequentially; record incremental JSONL:

  ```
  {query_index, category, query, expected_worker, expected_behavior,
   messages: [...], response: "\n\n".join(messages), conversation_id,
   latency_s, http_status, error, empty_messages, error_text,
   snapshot_tag, started_at, ended_at}
  ```

- Versioned runs (`runs/query_results_vN.jsonl` + `manifest.json`), `--resume N`, `--only`
  subset with carry-over rows, like `run_agent_evals.py`. NO retries on failures except token
  refresh (HEART: errors recorded as-is).
- Store `conversation` ids so individual rows can be traced later.
- Batch is ~30 × 7–10s = ~4–6 min; run in one go right after login so the snapshot stays coherent.

## Phase 4 — Grading, readout, outputs

- Deterministic readout: completion count, empty/error counts, latency p50/p95, route match
  (Kiran vs ZöChief), expected_behavior hit-rate, response length; numeric anchors checked against
  the snapshot (₹ totals, real customer names, amounts, followed-up names/count).
- Reuse `build_dashboard.classify_quality(record)` (needs the full record dict with `response`)
  for the 4-bucket quality split; add a `test-ask` branch or an account-specific renderer only if
  the generic page cannot consume the new fields.
- Optional claims/judge pass on response text using the kiran claim checker from
  `kiran_owner_run.py`; keep it calibrated and separate from deterministic checks.
- Deliverables: `accounts/kiran-hirafoods/runs/query_results_v1.jsonl`,
  `EVAL_READOUT_v1.md` (defects listed with exact query + observed text + expected), probe report,
  snapshot/entities; optional dashboard page. Commit locally, no push.

## Out of scope

Multi-turn approval/rule/day-rollover flows (stay on L3 `kiran_owner_run.py` scenarios), sends/
gating/timing and card UX (mock WhatsApp / L4), tool-selection grading (no tool data on this
surface), write paths on HiraFoods, and any change to the owner_chat graph deployment.
