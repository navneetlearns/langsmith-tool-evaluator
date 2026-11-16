# HiraFoods lane health probe — 2026-11-16

Ad-hoc check that every deployed chat-template lane on the HiraFoods workspace still
answers its own button label. **This is not an eval**: no `queries.xlsx`, no version
bump, no dashboard. One query per lane, record latency / tools / answer / error.

Workspace: `c331ac11-c3e8-4d42-a8d6-b8b04127354c` (phone 4040505050, prod creds).
Lane inventory came from `/hub/copilot/api/agent-platform/deployed-chat-templates`.

## Method

- Auth through the pipeline (`scripts/copilot_query_pipeline.py` → `CopilotAuth`); OTP is
  echoed back in the `sendOtp` response (SIGNIN flow), token valid 20 min.
- Per lane: `POST /hub/copilot/threads/init` with a fresh uuid and `chatTemplateCode = code`
  (`general` = `""`), then `POST /hub/copilot/stream` with **one** query phrased as the label
  the user actually taps — never an invented paraphrase.
- Throwaway probes were `/tmp/probe_agents.py` and `/tmp/probe3.py`. The canonical recipe is
  now `skill: zotok-copilot-eval` → `references/lane-health-probe.md`.

## Deployed lanes (durable facts, re-enumerate before trusting)

| code | id | prompt chars | kind |
|---|---|---|---|
| general | 0b7b0c0a-f9d2-4cdf-a464-7328ddddd0d8 | 21,457 | self-contained agent |
| order_to_dispatch | b7d05886-74c2-4ce0-a4ee-a201c9f068d0 | 6,649 | self-contained agent |
| collection_and_account_receivables | 26fc7c56-f2f6-4fe6-823c-91d0dfbbc1fe | 11,984 | self-contained agent |
| finance | dff1ce21-8bd6-4174-81b9-3cb3d3932f21 | 201 | router → finance pipeline |
| ask_chats | 71d19eb3-3423-4105-9263-c844c334c98e | 0 | router → chats_agent subgraph |
| ask_sheets | 28868ae0-92b4-40fd-b919-432eef4f7b31 | 151 | router → sheets subgraph |
| zo_merge | fd4151a2-b16a-4cc5-baac-1747b33ec794 | 97 | front-door router |

`zo_merge` prompt, verbatim: *"Zo Merge delegates read-only questions to Finance and Zo Ask
through its bounded parent workflow."* Prompt size is the tell: <300 chars = router/subgraph
entry point, fat prompt = self-contained agent.

## Results

| lane | probe query | status | latency | evidence |
|---|---|---|---|---|
| general | "Sengar Order" | ok | 8.5s | `search_customers_master`; refuses — "couldn't match to a customer record", asks for name/code/mobile |
| general | "Which orders are waiting for my OK?" | ok | 8.1s | `search_threads`; "no order-booking conversations in the last **24 hours**", offers to widen to 7 days |
| order_to_dispatch | "Orders to confirm" | **DEAD** | — | `threads/init` HTTP 403 `This chat template is not enabled for the workspace`, 3/3 attempts |
| collection_and_account_receivables | "Payments to collect" | flaky + non-deterministic | 9.6s / 10.3s | run 1: "I can't access the payment follow-up threads right now" (0 tools); runs 2–3 fine with 1–2 tools — but **10 customers** vs **20 customers** for the identical query |
| ask_chats | "Dispatch questions" | ok, stale data | 14.7s | 8,664-char answer; window **3–9 Nov** on 16 Nov — a week behind today |
| finance | "What is my total outstanding receivable right now?" | ok | 15.2s | ₹17,53,80,337 across 1,558 debtors; no tool events (thin/chat-style lane) |
| ask_sheets | — | not probed | — | needs a bound sheet; probe script `scripts/probe_ask_sheets.py` |

Auth path: first `sendOtp` returned **502 at the KrakenD gateway**; an immediate retry returned
201. `GET` on the same route returns 405 (route exists), and `/hub/copilot/*` stayed healthy
throughout — so this is an upstream flap, not a bad payload. Do not declare auth dead on one 502.

## Findings

1. **`order_to_dispatch` is listed as deployed but disabled for the workspace.** Deterministic
   403 on `/threads/init`, all three attempts. This is a workspace config defect, not an agent
   crash: the orders lane the product depends on is not reachable from this workspace at all.
   It must be re-enabled (or removed from the deployed list so the listing stops lying).
2. **The AR lane is non-deterministic on counts.** Identical query, back-to-back: "Found 10
   customers … 2 held out" then "20 customers are ranked for follow-up today". One sample
   cannot certify a count on this lane.
3. **The AR lane fails transiently with a five-second window.** Run 1 returned a graceful
   apology for an unavailable tool; retries answered normally. A single probe would have
   reported the payments agent as down.
4. **`ask_chats` answers stale.** On 16 Nov it answered from 3–9 Nov. The footer claims "your
   last 7 days"; the answer's own window is the truth and it lags by a week on this workspace.
   Correctness and coverage are separate questions — read the in-answer date range.
5. **`general` is a chat-search agent, not an order book.** "Which orders are waiting for my
   OK?" became `search_threads` with a 24-hour default window and found nothing. Digest counts
   and on-demand counts therefore legitimately disagree (different source, different window).
6. **`zo_merge` is the front door** the WABA self-chat routes through, fanning out to Finance and
   Zo Ask under a bounded parent workflow.

## Reproduction

```bash
cd ~/AgentWork/eval-dashboard
python3 scripts/enumerate_templates.py hirafoods   # 7 lanes + per-lane prompt dump
# then the per-lane loop (init fresh uuid → one stream query per lane) — see skill
# zotok-copilot-eval/references/lane-health-probe.md
```

## Open items

- Re-enable `order_to_dispatch` on `c331ac11` and re-probe; the 403 must be gone before any
  eval of that lane is meaningful.
- Find out why `ask_chats` tagged coverage stops at 9 Nov — tagging lag (`MessageFacts`) vs a
  stalled job. Same question the skill raises for the 29 Sep–12 Oct window.
- Pin the AR count determinism (10 vs 20) to a definition — "chaseable now" vs "worklist size"
  may be two different counters leaking into one sentence.
- `ask_sheets` and `zo_merge` still unprobed in this cycle.

## Addendum (same day) — finance leaks a placeholder into prose

Re-probe via the now-canonical `scripts/probe_lanes.py` in the skill, query "Who are my
biggest receivables?", 15.2s, no tool events:

> "Your biggest receivables are led by **[unverified]** and the list is still a review set,
> so confirm ageing before chasing." … "- **Ganesh Retail Traders 956** — review: ₹4,94,550;
> the largest exposure …"

The headline's "[unverified]" is a template slot that never got filled, and it directly
contradicts the next line, which names the largest exposure. Same failure class as the
hardcoded-headline pitfall: structure verifies, content lies. Worth a rule — grep any
finance answer for bracketed placeholder tokens (`[unverified]`, `[name]`, `{…}`) before
accepting it.

