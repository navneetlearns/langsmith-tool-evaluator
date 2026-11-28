# Eval Dashboard

Multi-account evaluation for ZoTok AI agents. Three complementary pipelines:

## Layout (organized 2026-09-29, commit 8bd197c; tidied 2026-10-01 — legacy runs → runs/legacy/, kccl plan doc → docs/plans/)

Root holds folders only (README is the index):

- `scripts/` — all Python (pipeline, eval_cli, renderers, generators, probes; SCRIPT_DIR = repo root)
- `docs/plans/` — eval plans + strategy/analysis docs (eval_plan, agent-eval-strategy,
  agent-eval-learning-resources, all *-eval-plan, reflexion-vs-copilot-analysis, memory-layer-design,
  finance-agent-memory-design — 2026-11-09 PROPOSED (rev 2 2026-11-10: + independent CL-Bench
  counter-evidence, reception/risk notes, three-arm eval control), finance clarify-ledger +
  metric-wiki design applying Anthropic's agent-memory article and the dreaming cookbook
  (docs only, no code),
  ask-groups-reflect-node-test-plan — EXECUTED 2026-09-29, verdict negative;
  goal-super-agent-architecture — 2026-09-30, committed 79f6551;
  ask-groups-kccl-multiturn-eval-plan — CANCELED 2026-09-28, decision trail;
  2026-10-01-ask-groups-koya-eval-run — EXECUTED, 30/30 v1 run;
  ask-sheets-tracker-builder-scenario — 2026-10-17 build-intent probe findings)
- `docs/reference/` — api-comparison-report, tool_registry; `docs/HEART.md` — eval principles
- `captures/` — network captures (copilot.zotok.ai.har, copiiiilot.zotok.ai.har)
- `logs/` — pipeline run logs (gitignored; copilot_query_pipeline writes logs/pipeline_run.log)
- `accounts/<name>/` — per-workspace config, queries, runs, readouts (ask-groups-reflect/ = reflect-node test: EVAL_READOUT_v1.md + runs, raw lesson buffer gitignored)
- `runs/` — legacy July-2026 surana-era runs under `runs/legacy/`; current runs live in
  `accounts/<name>/runs/`; `playground/` — REST playground eval; `langsmith-tool-evaluator/` — LangSmith tool eval + dashboard output, deployed to Pages

## Components

### 1. Copilot Eval (Direct API — SSE Streaming)

Tests the ZoTok Seller Copilot via the SSE streaming API. Auto-OTP auth, JWT refresh, per-account test queries from Excel.

```
python3 scripts/copilot_query_pipeline.py --account surana     # 80 Tally/ERP queries
python3 scripts/copilot_query_pipeline.py --account unifoods   # 60 WhatsApp-group queries
python3 scripts/copilot_query_pipeline.py --account hirafoods  # 80 Tally/ERP queries (Surana query set)
python3 scripts/run_agent_evals.py --account finance   # 30 CFO insight queries (agent template, 2026-09-18)
python3 scripts/run_agent_evals.py --account ar-agent  # 56 AR queries (Zainab) — v2 done 2026-09-24; v3 = 35-query re-run (q1–q35) DONE 2026-10-09; **v4 2026-10-13 = the 10 v3 no-answer rows only, 10/10 answered (they do NOT reproduce)** — see EVAL_READOUT_v2.md "Addendum 2"
python3 scripts/probe_ar_hirafoods_gate.py --account hirafoods-ar  # READ-ONLY 6-probe gate (ledger/signal/identity/B2 join) before any AR run

### 1b. Mock WhatsApp collections eval (`accounts/mock-whatsapp/`)

The Kiran/James payment-collection agent on the fake WhatsApp surface
(`api.zotok.ai/hub/copilot/mock-whatsapp`). Same eval repo, separate surface: a stdlib client
(`mockwa.py`) creates a shop, forces a known ledger, drives the owner and customer chats, and
captures every reply. Seed corpora: `seeds-ledger.json` (35 ledger/reconciliation/authority
cases) and `seeds-payments.json` (40 payment-claim, screenshot, bank/UPI and combined cases).
Runner: `run_ledger_eval.py --follow` waits for a real reminder in the 10–18 IST gate, then
injects the seed as that customer. Read `docs-eval-baseline-2026-11-28.md` before scoring —
it pins the deployed build and the reply matrix. QA docs and the issue sheet live in
`/mnt/f/Product/zotok/Mock Whatsapp/`.
python3 scripts/run_agent_evals.py --account hirafoods-ar   # 32 AR queries on HiraFoods c331ac11 — v2 DONE 2026-10-09, 32/32, 0 errors (generator: scripts/gen_ar_hirafoods_queries.py)
python3 scripts/run_agent_evals.py --account ask-groups # Ask Groups first GRADED run (phase 1.4 of strategy) — recon done, not graded
python3 scripts/run_agent_evals.py --account ask-groups-koya # Koya ws 72157c26 (login 7903329975) — 30 re-anchored queries (21/4/5); v1 run 2026-10-01 DONE 30/30, 0 fabrication; AI second-opinion review folded in (accounts/ask-groups-koya/EVAL_READOUT_v1.md); next run = user's own 30-query set
python3 scripts/run_agent_evals.py --account hirafoods-askgroups # HiraFoods ws c331ac11, ask_chats lane — v1 DONE 2026-09-30, 30/30; **v2 PLANT PREPARED 2026-10-13, NOT RUN (user gate on the 24/3/3 rows in accounts/hirafoods-askgroups/QUERY_SET_DRAFT_v2.md)** (readout + dashboard; generator: scripts/gen_ask_groups_hirafoods_queries.py; gate: scripts/preflight_agent_probe.py hirafoods-askgroups)
python3 scripts/enumerate_templates.py <account>                             # ask-groups Step-0.1: is ask_chats still deployed on the workspace? ALSO the lane-discovery tool: 2026-10-14 hirafoods = 7 templates (NEW: ask_sheets 28868ae0, zo_merge fd4151a2)
python3 scripts/probe_askgroups_gate.py --account <account> --version N      # ask-groups W1-W8 gate (live window, today, 7d, date-control, topic, refuse) — READ-ONLY
python3 scripts/probe_askgroups_entities.py --account <account> --version N  # ask-groups E1-E6 entity-grounding probe — READ-ONLY, before authoring entity rows
python3 scripts/finance_pipeline.py --print             # derive summary/findings/leaks from the run (writes accounts/finance/runs/v1/)
python3 scripts/eval_cli.py summary finance v1          # <=60-line summary (or: eval summary finance v1)
python3 scripts/eval_cli.py findings --open             # ranked actionable findings (or: eval findings)
python3 scripts/eval_cli.py show q21 [--full]           # one query: response, labels, judge, flags
python3 scripts/eval_cli.py diff v1 v2                  # per-query verdict changes + metric deltas
python3 scripts/eval_cli.py rerun --failed              # creates v2 (subset re-run, never overwrites)
python3 scripts/eval_cli.py gate --min-match 0.6        # CI gate: nonzero exit on pass rate < min
python3 scripts/render_finance_dashboard.py     # TWO-TAB finance page (plain-language + dev tabs; the page builder for finance)
python3 scripts/render_finance_static.py        # regenerates the OLD technical finance page (superseded as the default)
python3 scripts/build_dashboard.py --account surana             # Rebuild dashboard
python3 scripts/build_dashboard.py --account unifoods
python3 scripts/build_dashboard.py --account hirafoods
python3 scripts/build_dashboard.py --account finance
```

**Accounts:**

| Account | Queries | Categories | Focus | Latest Run |
|---------|---------|------------|-------|-------------|
| Surana Polycot | 80 | 9 | Tally, ERP, ledger, sales | v4 (79/80, 16.9s) |
| Unifoods | 60 | 10 | WhatsApp groups, orders, dispatch | v2 (59/60, 17.4s) |
| HiraFoods | 80 | 9 | Tally, ERP (Surana query set) | v4 rerun (79/80, 13.5s) |
| Collections (AR agent) | 80 | 10 | Receivables + WhatsApp confirmation (get_receivables) | v2 (80/80, 16.9s) |
| Finance Agent | 30 | 1 | CFO insight questions, ERP-only, clarify gate | v1 (2026-09-18): 20 answered / 9 clarify-parks / 1 fail |
| Ask Groups Agent | 12 (recon) | 1 | WhatsApp-group message traffic (Zainab, ask_chats lane) | recon v1 (2026-09-23): 12/12, ~14s — RECON, not graded; data inventory only. Trace 4 (2026-09-28): repeat-issue queries fall back to request-list (spec-DSL cap gap); also seen on support workspace 05f67562 |
| Ask Groups (Koya) | 30 (capped from 40) | 1 | Koya ws 72157c26, ask_chats lane (login 7903329975) | probe v1 (2026-09-28): 8 live, 0 errors, ~12s — tagged window 25-26 Sep only (data-gap diagnosis: `accounts/ask-groups-koya/PROBE_NOTES_v1.md` + /mnt/d/Zochief/chats_agent/KOYA_DATAGAP_ANALYSIS.md); re-probe 2026-10-01: coverage 25 Sep→1 Oct, 30-Sep DPR tagged → set re-anchored to live window (split 21/4/5) + **v1 run 2026-10-01: 30/30, 0 failed, avg 17.8s, 0 fabrications** — 17 ANSWERED / 10 NEAREST_SHAPE / 3 CLEAN_REFUSAL; DPR-status + purchase + dispatch + plan-vs-actual answer from tagged evidence; REFUSE drift (2 rows) + no clarify-ask + production-figures corpus gap flagged; readout `accounts/ask-groups-koya/EVAL_READOUT_v1.md` |
| Ask Groups (HiraFoods) | 30 (user-approved) | 10 | HiraFoods ws c331ac11, ask_chats lane — deployment CONFIRMED 2026-09-30, re-confirmed 2026-10-13 (id 71d19eb3, prompt_chars=0) | v1 run 2026-09-30: 30/30, 0 failed, avg 13.2s, 0 fabrications — workspace VIABLE; readout + EVAL_READOUT_v1.md + dashboard; findings: repeat_issues cap gap (NEAREST_SHAPE), REFUSE classes drifted (photo_content/event_timing no longer refuse), coverage-proportion q answered with group-count shape, no working clarify-ask · **v2 PLANT PREPARED 2026-10-13, RUN NOT STARTED (user gate on the rows)**: all four gates green (gate_probe_v3 8/8, entity_probe_v2 6/6, preflight GATE-PASS); corpus re-anchored to 29 Sep–12 Oct 2026 at 83.1% tagged (1,447/1,741), 734 msgs/7d; draft 24 ANSWER / 3 CLARIFY / 3 REFUSE, generator rewritten with a `--out` flag so validation never touches committed queries.xlsx. Two gate findings: W4 contradicts W1/W3 on the coverage window; Paridhi Apparels is a live customer in these groups |
| AR Agent | 56 (user set) | 8 | WhatsApp↔ERP reconciliation, commitments, invoices (Zainab) | v2 run 2026-09-24 (56/56, EVAL_READOUT_v1) · v3 re-run 2026-10-09: q1–q35 only (35 live, 0 errors, avg 26.9s) — judged 10 solid / 4 partial / 5 honest can’t-do / 5 false-unavailable refusals / 1 wrong / 10 no-answer · **v4 2026-10-13: those 10 no-answer rows re-run alone → 10/10 ANSWERED, 0 errors, avg 50.8s** — the empties are transient (0/10 had an interrupt in either run), judged 7 answered / 3 scoped honest refusals / 0 wrong; bill 15293 confirmed not-in-ERP for a 3rd run → the query-set anchor is wrong, not the lookup. Readout EVAL_READOUT_v2.md (+ Addendum 2) · q36–q56 + CLARIFY controls still unrun · dashboard NOT rebuilt for v4 |
| Ask My Sheets (ask_sheets) | 9 probe queries | — | HiraFoods ws c331ac11, connected Google Sheets, dedicated sheets subgraph (lane discovered via template enumeration — no local files existed) | **probe only 2026-10-14, NO eval**: chat-style wire, tools=[] faithful (NO tool events — grade behaviour + provenance footers + arithmetic, never tool_calls); picker UX = CLARIFY class (even nonexistent sheet names get the picker, no "no such sheet" refusal); multi-turn by design (pick binds sheet per thread); FAB BAL arithmetic verified exact; defects: picker-turn answer contradicts itself run-to-run, post-bind column-type misread, register flips, one negative latency; **build-intent probes 2026-10-17** (bound "build a 'PA Tracker' tab" ask → in-chat tracker card 1/4 runs / build-fail 3/4; explicit persistent ask → clean refusal; `ui` SSE event = gradeable card; scenario: `docs/plans/ask-sheets-tracker-builder-scenario.md`). Probe: skill `scripts/probe_ask_sheets.py` (in-memory override, nothing written); map: skill `references/ask-sheets-hirafoods.md`. Sibling lane zo_merge deployed, NOT probed |

**Lane health probe (2026-11-16, NOT an eval):** `docs/plans/2026-11-16-hirafoods-lane-health-probe.md` —
one query per `chatTemplateCode` on hirafoods, phrased as the label the user taps. 7 lanes enumerated;
`order_to_dispatch` answers `threads/init` with **HTTP 403 "This chat template is not enabled for the
workspace"** (listed as deployed, unreachable in fact) · AR lane flaky (first run: "can't access the
payment follow-up threads") and non-deterministic (10 vs 20 customers for the identical query) ·
`ask_chats` answered from 3–9 Nov on 16 Nov (tagged window a week stale) · `general` is chat-search
with a 24h default window, not an order book · finance OK 15.2s (₹17,53,80,337 / 1,558 debtors) ·
`sendOtp` 502s at the KrakenD gateway intermittently while the rest of the API is healthy (retry, don't
declare auth dead). Recipe: skill `zotok-copilot-eval` → `references/lane-health-probe.md`.

**Strategy & learning docs (2026-09-28, committed):** `docs/plans/agent-eval-strategy.md` — four-agent
operating model (AR + Finance + order-to-dispatch + Ask My Groups): pillar contracts, delta-vs-
baseline gating with significance, classification-churn metric, golden-set governance, online layer.
`docs/plans/agent-eval-learning-resources.md` — curated reading list (LangChain, Red Hat, Octomind, Agents
Honestly, Armalo, ADK rubric-judging).

**Agent-template evals (2026-09-18):** deployed `chatTemplateCode` agents (finance,
collection_and_account_receivables, order_to_dispatch, general) run through
`scripts/run_agent_evals.py` (two-turn-aware: interrupt parks flagged, JSONL schema carries
expected_behavior + expected_tool). Parser fixes landed this session: full answers arrive as
`ui` > payload > data.markdown (were dropped); SSE `error` + `interrupt` events now captured
(402 quota hits no longer misread as no_data). build_dashboard.py is clarify-aware: parks render
as a CLARIFY bucket (not fail), plus an expected-vs-observed behavior matrix and a refusal-trust
banner when records carry expected_behavior. Live: https://navneetlearns.github.io/langsmith-tool-evaluator/finance/

**AR agent eval prep — Zainab workspace (2026-09-23):** the AR agent (collection_and_account_receivables)
is evaluated on Zainab Enterprises (workspace d53279c2-0f92-42ea-876d-1c57770f5184, login 9029012960) —
hirafoods was assessed unusable for AR (no WhatsApp data — 2026-09-23 finding, since STALE:
the 2026-09-30 hirafoods ask-groups run proved live WhatsApp traffic, 6 groups / 366 reqs / 5d).
AR stays on Zainab per prior decision (ERP-side AR surface + fabric corpus). Sequence per user decision: ask-groups recon FIRST
(accounts/ask-groups/, lane ask_chats — 12 probes 12/12, avg 14s, RECON not graded;
RECON_DATA_INVENTORY.md: 257 active groups/7d, tagged corpus ~10k msgs/week, 61% untagged
disclosed, payment chatter sparse (9 payment requests/7d, ₹5,192), customer aliases harvested),
then AR Phase-1 harvest (scripts/probe_ar_harvest.py + probe_ar_harvest2.py, 13 probes →
harvest_results_v1/v2.json): data-presence gate PASSED (ar_position ₹233.22Cr / 545 customers,
₹228.95Cr overdue, worklist 10 ranked/32 held), deployed tool surface DISCOVERED
(get_receivables, list_invoices, ar_position, ar_worklist, ar_promises, ar_payments_reported,
search_threads, search_customers_master — the design-notes query_ar family is NOT deployed;
no identity-shortlist tool; resolver inconsistency flagged: named lookups sometimes fall back
to windowed get_receivables and fail), entities.json rebuilt for Zainab (hirafoods values
gone), and the user's 55-question set enriched + labeled into queries.xlsx.
Plan: ar-agent-user-queries-eval-plan.md (Phase 1 executed; blocked on label review).
AR v1 RUN (2026-09-24): 56/56 queries executed on Zainab (accounts/ar-agent/runs/query_results_v2.jsonl,
EVAL_READOUT_v1.md) — 24 success/14 no_data/14 clarify-parks/4 marginal raw, judged 38
answered-with-value; see readout. AR page = docs/ar-agent/index.html, three-tab build via
scripts/render_ar_dashboard.py (plain-language Overview + For-developers + Raw I/O & thread IDs —
the third tab lists every record's thread_id and its full untrimmed input/output; quotes pulled
from the run file at build time; hand-graded scorecard 9/21/7/2/3/14, footnote'd). Use
render_ar_dashboard.py, NOT build_dashboard.py, to rebuild the ar-agent page (build_dashboard
still builds the other accounts).
PUSHED to origin/main 2026-09-24 (through 804006d + scorecard-tile fix; Pages live).
AR v3 RE-RUN (2026-10-09, user: "run these queries on zainab but only 35"): q1–q35 run live
(accounts/ar-agent/runs/query_results_v3.jsonl, log logs/ar_agent_v3_35q.log) via
`--only 1..35`; rows q36–q56 in that file are carry-over from v2, byte-identical, NOT re-run,
and the page renders only the 35 fresh rows (render_ar_dashboard `fresh_max: 35`).
0 errors, avg 26.9s / median 23.6s / max 81.6s. Headline: **10 of 35 no answer** — 7 fast
empties (2.2–4.6s, NO interrupt event, so NOT clarify parks — corrected 2026-10-11) + 3
dropped renders where tools ran and no text arrived (q11, q15, q22); all 10 sit in q11–q23
while q1–q10 answered 10/10. vs v2 on the same 35 rows: 10 regressions (q11,q12,q15,q16,
q18–q23 answered→empty) against 4 fixes (q3,q6,q26,q35 empty→answered) = net −6 answered.
Second defect: 5 refusals (q6, q7, q26, q28, q30) claim WhatsApp data is unavailable while the
same run reads 116 chat claims and quotes messages. Tool surface changed again (get_collections /
ar_payments_reported / ar_promises / getCustomerAccountData + NEW spawn_filter_agent,
getCustomerAccountData, getCustomerAnalytics; no query_ar* at all) — strict 13/35 (37%),
lenient 27/35, 0 format violations. Readout: accounts/ar-agent/EVAL_READOUT_v2.md; dashboard
rebuilt + qa_dashboards.py updated to the fresh-35 spec (QA VERDICT: PASS).
CORRECTION 2026-10-11 (readout Addendum): the `interrupt` SSE event DOES reach the wire (v2
fired it on 14 rows, incl. both ASK_BACK controls q46/q51); the payload is captured by
copilot_query_pipeline but DROPPED by run_agent_evals.py, which never reads res["interrupt"]
— a harness gap, not a backend defect. The v3 empty rows carry no interrupt at all, so the
earlier "7 silent parks = lost clarify questions" framing was wrong.
PUSHED to origin/main 2026-10-11 (04a7a48; also carried 9d8ecfa ask-groups v2 prep). Pages
deploy run 38122829854 success; served AR page sha256-verified byte-identical to local
(016efd7f…, 182,454 bytes). Dashboard live at /ar-agent/.
Queries are generator-owned (scripts/gen_finance_queries.py; the AR 70-query draft was
superseded on 2026-09-23 by the user's own set — scripts/gen_ar_user_queries.py, 56 rows,
54 ANSWER / 2 CLARIFY, 8 sections, enriched on live Zainab anchors).

**AR agent eval — HiraFoods RUN (2026-10-09):** the user approved the 32-row HiraFoods draft and said
run it. The AR lane IS deployed and enumerable on c331ac11 (`collection_and_account_receivables`,
id 26fc7c56; the 2026-09-24 "endpoint never lists AR codes" note is stale). Read-only gate probe
(scripts/probe_ar_hirafoods_gate.py → runs/gate_probe_v1.jsonl) answered G2 LEDGER GREEN
(total outstanding ₹57,77,21,622.19; 14,592 pending invoices), G3 WA-SIGNAL GREEN
(ar_payments_reported: 1 unresolved claim, Lakshmi Agencies & Co 84 / INV-4007), G4 IDENTITY PARTIAL
(the WhatsApp display name does NOT resolve), G5 GREEN; the plan's B2 "invoice × promise JOIN refuses"
boundary is INVERTED here — the join answers. Full run: 32/32 rows, 0 errors, avg 16.3s
(accounts/hirafoods-ar/runs/query_results_v2.jsonl). Judged 19/32 pass-class, 0 fabrication, 0 format
violations; the 13 non-pass rows partition disjointly into 6 lookup-path (name-resolution q1/q4/q5,
invoice-lookup q12/q14/q20), 2 silent empty responses with no interrupt event, 3 scope errors
(1 over-refusal + 2 out-of-scope product answers) and 2 reliability singletons (q9 failing tool
path, q16 transient) — affected ≠ lost: the name defect touched 5 rows and the invoice defect 6, but
q2/q32/q11 still behaved acceptably.
Tool surface is a THIRD mix (13 tools; NOT one query_ar-family call) → strict labels 9/27 (28%) are a
label artifact. Artifacts: accounts/hirafoods-ar/{config.yaml, entities.json, queries.xlsx (generator
scripts/gen_ar_hirafoods_queries.py), QUERY_SET_DRAFT_v1.md, EVAL_READOUT_v1.md, runs/analysis_v2.json,
runs/judgments_v1.jsonl}; page docs/hirafoods-ar/index.html; QA scripts/qa_dashboards.py (Playwright,
figures asserted against the run files — it caught a gate-probe figure cited on the page). Readout:
accounts/hirafoods-ar/EVAL_READOUT_v1.md. Pushed 2026-10-09 (33b42ba run + 00cbe5c raw-IO/thread-id
tab); Pages live at /hirafoods-ar/.

**Derived-artifact pipeline + eval CLI + static dashboard (2026-09-19):**
`scripts/finance_pipeline.py` derives a single source of truth from the raw JSONL
(outcome taxonomy answered/hard_refusal/parked/error, expected-vs-observed verdicts, value mix,
latency by outcome, deterministic content checks, leaks with matched strings + judge provenance)
into `accounts/finance/runs/v<N>/{summary.json, findings.json, judgments.jsonl, leaks.jsonl,
results.jsonl}` — invariants asserted at build (outcomes/verdicts sum == queries; judged+parked+error
== 30; this is what catches "10 failed" vs "1 failed" conflicts). `eval_cli.py` is the agent-facing
surface: `summary / findings --open / show qN / diff / rerun --failed / gate --min-match 0.6`, all
with `--json`; rerun passes `--only` to run_agent_evals.py which pre-seeds untouched rows from the
prior run so v2 stays diffable.

**Redesign (2026-09-19, dev-audience):** `scripts/render_finance_static.py` builds the finance
dashboard with a sticky side nav and 7 server-rendered sections (summary + clickable outcome bar +
KPI cards + 4-step pipeline; findings grouped by agent component with "done when" tests; results
with expected-vs-observed heatmap, mismatch-first query explorer + client-side filters only and
`#qN` deep links, value by tier/family, latency dot plot by outcome with the 300s timeout marked;
how-we-evaluated incl. deterministic checks + leak hits with matched strings; how-we-labeled with
per-query label cards for all 30, disputed tier/tool/family flags and a FinGAIA-definitions TODO;
limits & trust; reproduce with rerun commands + absolute raw links). All content is server-rendered
— view-source shows every row, zero external CDNs, inline JS only for the explorer's filters.
Build fails on invariant violations (sums == 30, all 30 deep links, no relative `../../` hrefs).
The pre-redesign page is preserved at `docs/finance/legacy/` with a SUPERSEDED banner until the new
page is verified. Verdict provenance is surfaced on-page: 13 match / 4 partial / 12 mismatch / 1
error (recomputed from the JSONL, not the earlier hand count). Other accounts build byte-identical
pages (verified head-vs-head). See `accounts/finance/runs/v1/summary.json`.

**Finance v2 rerun (2026-09-24, post PR #20789 — BE 983a4293b3 latency + b87d4113ff correctness):**
same 30 CFO queries on hirafoods. Headline vs v1: answered 16→20, parks 9→5, errors 1→0
(q20's 244.7s IncompleteRead fail now answers in 20.6s), answered latency median 47.2s→21.4s
(max 211.9s→30.7s — parallel vote + adaptive poll + client reuse), match 13→15.
Measured fixes: "days days" 30→0, "[unverified] to [unverified]" 2→0,
reconcile-boilerplate-open 14/20→0/20, answer-stats footer live. **Regression: literal
"[unverified]" 2→48 across 15 answers (F16 keyed refs that don't resolve; decision figures
eaten — q9's whole recommendation is placeholder; the grounding-footer removal tally doesn't
match the rendered count).** Unchanged: clarify-gate drift (~30% park rate), cross-answer
template reuse, ".. I can work" nits. Value: 14 L4 / 4 L3 / 1 L2 (q9 hollowed) / 6 REF, 0 L5
(the rigid template killed proactive answers). Full: `accounts/finance/EVAL_READOUT_v2.md`.
Tooling fixed this run: renderer findings/KPI/pipeline/TL;DR/latency were hardcoded v1 content
(now computed per version, resolved-state findings); zero-key invariant bug on clean runs;
`value_phase2_judge.json` is version-less — v2 re-judged in-session, v1 backed up
(`value_phase2_judge_v1.json`); eval_cli positional order is `diff finance 1 2`.

**FinGAIA grounding + relabels + leak rules (2026-09-19, pass 3):** TODO replaced with the actual
paper (arXiv:2507.17186v2): tiers now carry the paper's step/tool-count definitions (L1 ≤5 steps
1-2 tools; L2 5-7 steps >2 tools; L3 ~10 steps coordinated multi-tool) with an explicit
"adapted from FinGAIA — no ground-truth answers, no tool events" note; error taxonomy updated to
the paper's five Appendix B types (Data Type Handling, Financial Terminological Bias, Operational
Process Awareness Barrier, Hallucinatory Financial Reasoning, Entity-Causation Misidentification)
with Craft flagged as a LOCAL EXTENSION; the single DataTypeHandling hit (q1 placeholder) is
surfaced as not matching the paper's unsupported-input-type definition; limits note the paper
relied primarily on manual review vs this run's LLM-only 0-human-reviewed grading. KPI "13/30
decision-grade" relabeled "L4/L5 by skeleton coverage (element presence)" with a limit note.
"Zero fabrication" claims reworded to "none detected (1 judge, 20 answers)" and cross-linked to F2.
Leak section: every hit labeled likely-false-positive with matched strings; new heuristic rules
`data_availability` (supplied/returned/provided rows|results — 5 hits) and `requested_ref`
(requested — 1 hit) added to finance_pipeline.py with per-rule notes; new finding F10 covers the
cookie-cutter data-availability phrasing in q1 q15 q19 q25. Deep links now open the target
`<details>` row on load (tiny inline hash-opener, verified by QA). QA suite now 25 checks, all pass.

**Light minimal redesign + TL;DR (2026-09-19, pass 4):** the finance page no longer inherits the
shared dark template palette (dark-on-dark was unreadable). New self-contained light theme: page bg
#f8fafc, cards white, ink #0f172a, muted #475569 (~7:1 contrast), dark 700-800 outcome/verdict
shades for text and bar segments with white labels, blue links #1d4ed8, subtle tinted flags/scaffolds.
A TL;DR strip sits at the very top (id="tldr", also in the side nav): one-line verdict, chip stats
(L4/L5, behavior match, wrongly parked, fabrication, leak hits), priority-finding chips linking to
F1-F9 anchors, and jump links to all 7 sections — the "short version" above the full summary.
Zero dark hexes remain in the rendered page (asserted); QA 25/25 pass; surana byte-identical
modulo date-stamp.

**QA lesson (2026-09-19, user-caught bugs):** structural checks (row counts, section markers, zero
console errors) do NOT catch wrong cell values or dead links — they passed while the behavior matrix
showed all-zeros and the banner JSON links 404'd. Hard build failures now: (1) cross-source
consistency — behavior-matrix column sums must equal summary.outcomes and every per-query row must
carry non-empty outcome/verdict (regression-tested); (2) no relative `../../` hrefs (Pages publishes
only docs/). When verifying a rebuilt page visually: assert VALUES against the derived JSONs and
resolve every data link against the live site; use Playwright `is_visible()` for collapse checks —
`getComputedStyle`/`getBoundingClientRect` on children of a closed `<details>` return phantom
display:block/stale boxes (the UA hides the content slot, not the child style).

**Response-Value analysis (Finance v1, 2026-09-18):** three-phase CFO-lens audit of the 30
answers — value added to an Indian SMB distributor/manufacturer CFO, beyond data fetch and
beyond re-stating the same info. Phase 1: `scripts/analyze_finance_value.py` (deterministic:
boilerplate share, cross-answer repetition, info density, figure consistency ledger — no LLM).
Phase 2: in-session cross-family judge (deepseek-v4 vs producer gpt-5.4-mini, no external API
calls) with binary rubric + FinGAIA error-code axis → `accounts/finance/runs/value_phase2_judge.json`
(every verdict carries a verbatim-asserted quote). Phase 3: shadow-answer skeletons per query
family, graded element-by-element. Result: 13/30 asks delivered decision-grade support (L4/L5),
0 data-dump answers, 5 correct refusals, 0 fabricated figures; the real defect is cross-answer
template reuse (same top-5 customer block in 9–12 answers, same KPI trio, same reconcile
boilerplate ×14). Artifacts in `accounts/finance/`: VALUE_READOUT_v1.md (owner-facing),
VALUE_SCORECARD_phase1.md, VALUE_JUDGE_phase2.md, VALUE_GRADE_phase3.md. build_dashboard.py now
renders a "Response Value" section (L4/L5 · L3 · data-dump · refusals cards + FinGAIA error-code
chips + per-row value badges) automatically when `runs/value_phase2_judge.json` exists — other
accounts build byte-identical pages.

**HiraFoods v2 (items-only subset, 2026-08-08):** 17 queries (Products & Items + Items categories only). 16/17 API success, 1 fail (SSE IncompleteRead). Response quality breakdown: 1 success, 3 marginal, **12 no-data**, 1 fail. Original finding: the HiraFoods workspace appeared to have no product-level data.

**HiraFoods v3 (full run, 2026-08-18):** 79/80 API success, 1 fail (q74 SSE read timeout at 591.9s). Quality: 51 success / 15 marginal / 13 no_data / 1 fail (vs v1: 42/19/19/0). **The v2 "no product data" finding is SUPERSEDED — the workspace gained product-level data** (Items: 5/7 success, Products & Items: 6/10 success vs 12/17 no_data in v2). Avg 13.2s excl. the timeout (v1: 11.5s). Weakest areas: Outstanding & Payments 5/10 marginal (hedged answers), Reports & Analytics 4 no_data ("no customers found" for dormant/decline reports).

**Response quality metric (v3, added 2026-08-08):** the dashboard now classifies responses into 4 buckets instead of 3. The new `no_data` bucket captures responses where the API succeeded technically but returned zero useful data to the user (no products found, couldn't complete request, try again, no matching rows, etc.). This distinguishes "graceful empty responses" from real technical failures. Detection uses pattern matching on response text against ~18 no-data indicators.

**New metrics (v2):**
- **Tool Selection Accuracy** — % of queries where actual tool matches expected_tool from Excel
- **Step Count per Completion** — avg/min/max SSE status transitions per query

**File structure:**
```
accounts/
├── surana/
│   ├── config.yaml          # Phone, workspace, seller details
│   ├── queries.xlsx         # Test queries (Format A: bold headers)
│   └── runs/                # Versioned JSONL + manifest
├── unifoods/
│   ├── config.yaml
│   ├── queries.xlsx         # Test queries (Format B: column-based)
│   └── runs/
├── hirafoods/
│   ├── config.yaml
│   ├── queries.xlsx         # Test queries (Format A: bold headers)
│   └── runs/
langsmith-tool-evaluator/docs/
├── index.html               # Landing page (links to all dashboards)
├── template.html            # HTML template
├── surana/index.html        # Surana dashboard
├── unifoods/index.html      # Unifoods dashboard
└── hirafoods/index.html     # HiraFoods dashboard
scripts/
├── verify_account_config.py # Probe: parse config with pipeline's own loader, assert fields
└── preflight_otp.py         # Probe: confirm phone registered on env before a long run
```

**Pipeline Modes:**

The pipeline supports incremental writes and resume capability:

```bash
# Standard run (auto-increment version)
python3 scripts/copilot_query_pipeline.py --account hirafoods

# Explicit version number
python3 scripts/copilot_query_pipeline.py --account hirafoods --run 5

# Resume partial run (e.g., after timeout at query 8)
python3 scripts/copilot_query_pipeline.py --account hirafoods --resume 4
```

- **Incremental writes**: Each query result is written to JSONL immediately (not buffered until end)
- **Resume capability**: If a run fails or times out, `--resume` picks up from where it left off
- **Version selection**: Use `--run` to specify exact version number

**Dashboard Versioning:**

Build dashboards for any historical version:

```bash
# Build latest version (default)
python3 scripts/build_dashboard.py --account hirafoods

# Build specific version
python3 scripts/build_dashboard.py --account hirafoods --version 1
python3 scripts/build_dashboard.py --account hirafoods --version 2
```

### 2. LangSmith Tool Evaluation

Evaluates tool-selection accuracy in traced LangSmith runs using an external LLM judge (OpenCode/DeepSeek).

- `langsmith-tool-evaluator/evaluate_project.py` — CLI entry point
- `langsmith-tool-evaluator/docs/` — published dashboard

**LangSmith account wiring** (`.env`, gitignored — never commit):

| Var | Value |
|---|---|
| `LANGSMITH_API_KEY` | `lsv2_pt_…` — new ZoTok/ZoChief account (re-attached Aug 7 2026, see eval_plan.md Part 13) |
| `LANGSMITH_ENDPOINT` | `https://api.smith.langchain.com` |
| `LANGSMITH_PROJECT_NAME` | `seller-copilot-agent` |

Copies exist at `langsmith-tool-evaluator/.env` (runnable) and `eval-dashboard/langsmith-tool-evaluator/.env` (mirror). Old key backed up to `.env.bak-20260807`. Verify connectivity:

```bash
cd langsmith-tool-evaluator && python3 evaluate_project.py --limit 5
```

Note: traced runs currently show `get_sales`, `think`, `write_todos` (plus `*_node` chain/LLM runs). `docs/reference/tool_registry.md` must include every traced tool the judge should recognize, or runs score 0.00 for "tool not in registry".

### 3. Playground Eval (Direct API — REST)

Tests WhatsApp bot preview API (`POST /hub/bot/api/v1/chat/preview`) — welcome bots, intent bots, custom trigger action bots. No auth, single-shot JSON responses.

- `playground/playground_pipeline.py` — main test runner
- `playground/build_dashboard.py` — dashboard generator
- `playground/scenarios/` — per-bot test case definitions

## SSE Dialect Differences

Copilot accounts stream one of two SSE protocols — the stream is determined by the workspace/copilot configuration, not by query type:

| Event | Surana (agentic) | Unifoods (chat-style) | HiraFoods (chat-style) |
|-------|--------|----------|---------|
| Connection | — | `connected` | `connected` |
| Status/thinking | `thinking`, `analyzing` | `status` | `status` |
| Tool planning | `tool_start`, `tool_done` | `todo` (plan steps only) | `todo` (plan steps only) |
| Response text | `message`, `formulating` | `token` (streaming) | `token` (streaming) |
| UI rendering | — | `ui` | `ui` |
| Suggestions | `suggestions` | `suggestions` | `suggestions` |
| Done | `done` | `done` | `done` |

**Key finding (confirmed on 3 accounts)**: Surana streams an agentic protocol where tool executions are exposed (`tool_start`/`tool_done` → captured as tool calls). Unifoods and HiraFoods stream a chat-style protocol — the copilot executes tools server-side and only emits `todo` (plan-step intents, e.g. "Fetch sales grouped by district…", NOT tool calls), `token`, and `ui` events. Tool accuracy truthfully shows 0% for chat-style accounts until the backend surfaces tool events in SSE.

## Live Dashboards

- Landing: https://navneetlearns.github.io/langsmith-tool-evaluator/
- Surana: https://navneetlearns.github.io/langsmith-tool-evaluator/surana/
- Unifoods: https://navneetlearns.github.io/langsmith-tool-evaluator/unifoods/
- HiraFoods: https://navneetlearns.github.io/langsmith-tool-evaluator/hirafoods/

## Principles

See `docs/HEART.md` for the governing eval principles.
