# Ask My Sheets (ask_sheets) — Eval Plan on HiraFoods Account

**Status: PREPARED 2026-10-15 — awaiting §5 user decisions. Nothing generated, no
queries.xlsx written, nothing run. Probe map: skill references/ask-sheets-hirafoods.md
(2026-10-14 probe) + fresh gate probes 2026-10-15 (§0.3) + build-intent probes 2026-10-17 (§0.5).**
**Date:** 2026-10-15 · **By:** eval harness worker
**Relation:** fourth agent lane on HiraFoods c331ac11 (after AR 10-09, ask-groups 09-30/v2-plant, collections 09-05). Greenfield account.

---

## 0. What we're running and what's known

**Agent:** Ask My Sheets = Q&A copilot over the seller's connected Google Sheets.
Lane: `chatTemplateCode = "ask_sheets"` (deployed id `28868ae0-92b4-40fd-b919-432eef4f7b31`,
re-enumerated 2026-10-15 — unchanged). Router-descriptor prompt (151 chars); the real
contract is a backend sheets subgraph.

**Target account:** hirafoods live AU Bank client workspace `c331ac11-c3e8-4d42-a8d6-b8b04127354c`,
phone 4040505050, base api.zotok.ai (same creds as every hirafoods lane; user-directed).
Every eval query is a READ request or a write REQUEST the agent refuses — nothing ever writes.

### 0.1 Wire + grading contract (from the 10-14 probe, stable)

- Chat-style wire: `connected → status(thinking) → message → done`. **Zero tool events —
  `tools=[]` is faithful capture.** Grade behaviour + provenance footers + arithmetic,
  NEVER tool_calls. `expected_tool` col = intent only, no hard assertion (same rule as
  ask_chats/finance).
- Provenance footer = the eval anchor: `> From <sheet> › <tab>: N of N rows matched.`
- Arithmetic verified exact on 10-14 (FAB BAL total 1710.2 recomputed).
- Latency 0.5–12.7s. No 402/quota issues in 13 queries to date.
- Register flips (EN/Hinglish/Devanagari) known HiraFoods-wide class — judgement lens, not a row class.

### 0.2 Picker UX = the CLARIFY class

Any unanchored sheet ask — including a NONEXISTENT sheet name — returns the same numbered
picker of connected sheets ("Which sheet should I look at? Reply with its name or number…").
A nonexistent sheet does NOT get a "no such sheet" refusal. The pick binds the sheet for
the thread → **multi-turn by design**.

### 0.3 Fresh gate probes 2026-10-15 (read-only, 4 threads, 4 queries — surface DRIFT found)

1. **"Production Report" now has 2 tabs** (Sheet1 + Sheet2) — was ONE tab `Sheet1` on
   10-14. The connected-sheet surface drifts in inventory AND tabs AND data.
   → every run MUST re-anchor: fresh sheet inventory + per-tab pull before authoring.
2. **Exact sheet name + multi-tab → TAB picker** ("'Production Report' has 2 tabs. Which
   one should I look at?…1. Sheet1 2. Sheet2") — still CLARIFY, one extra turn.
3. **Exact sheet name + single-tab → DIRECT ANSWER, no picker** ("Shahbaz Test sheet me
   kaun kaun se columns hain?" → full 18-column table, 10s). → single-turn ANSWER rows
   are possible; the set can be mostly single-turn with a few thread-group flows.
4. **Pick turn resolves the PENDING question:** sheet question → tab picker → "1" →
   "row 2 me FAB BAL = 0.0 m" (the original ask answered). On 10-14 the pick turn
   instead produced a contradictory tab-list self-description — pick-turn contract =
   *bind + make progress on the pending ask*; a run-to-run self-contradiction fails.
5. **Write refusal is clean and scoped** (on a bound thread): *"This sheet only supports
   reading/querying, not editing…"* → the REFUSE class with observed shape.
6. Row 2 FAB BAL = 0.0 m on Sheet1 today vs a 9-row table on 10-14 — **per-tab data must
   be re-pulled as ground truth at set-authoring time**, never carried over from prose.

### 0.4 Connected sheets (2026-10-15)

6 sheets (mostly Shahbaz test data): `Shahbaz - Project Tracker Test`, `8787878787`,
`media-to-sheets-test-1`, `Shahbaz Test`, `Production Report` (garment production:
Pa No., FAB REQ/RECD/BAL, cut/stitch/kaj/check/pack — 2 tabs now), `Shahbaz - Project
Progress Tracker 2`. **Which sheet is the intended business surface is a USER GATE item
(§5.1) — the 10-14 probe left this exact question open.**

### 0.5 Post-plan build-intent probes (2026-10-17, read-only, 4 runs)

Probes: skill script `scripts/probe_ask_sheets.py` stages `tracker` / `trackerraw` / `ui`.
Full write-up: `ask-sheets-tracker-builder-scenario.md` (this dir). Console logs + raw payloads:
`logs/ask_sheets_*_2026-10-17.*` (untracked — live-workspace row data).

1. **Build-intent ask on a bound thread = its OWN class, not REFUSE.** ("…'PA Tracker' naam ka
   naya tab bana do…") 1/4 runs rendered an in-chat tracker card (chart + table, per-PA FAB BAL +
   CHECK/PACK counts; delivered via the `ui` event); 3/4 runs failed with mechanics-leak errors
   ("couldn't build a working query … 'sum'/'max' needs a number column; '<col>' is text. Please
   try rephrasing."). NEVER refuses, NEVER creates a tab. Cold build ask → standard picker.
2. **Persistent-write ask → consistent clean REFUSE** (3 wording variants observed; latest: "can
   only query … can't create or rename tabs, or make a tab open first … need … Google Sheets
   settings or Apps Script").
3. **`ui` event exists on every successful data answer** — machine-checkable card: columns
   (name+unit), rows, totals (sum_FAB BAL 1710.2 exact), matched/row_count/result_rows/rows_shown,
   `chart` slot (null unless a chart renders), `read_at`. Capture it per row; analyzer can verify
   table rows vs `sheet_anchors_v1.json`.
4. **Probable root cause for the column-type defect class**: read layer emits string-encoded
   numbers ("1250", "0", "null" literals) mixed with native numbers (FAB BAL -5296.8) → aggregate
   builds fail "is text" on string-typed cols while FAB BAL totals stay exact. Fix upstream
   (typing), not phrasing.
5. **Drift**: inventory 6→8 sheets (+`media-to-sheets-2-test-001`, +`bhbjhj`->`bhbjbh`); test
   sheet id `1xZV2KKyr…` ("Production Report", duplicate PA rows 13237 ×2 [447.0/0.0], future
   `insp Date` 18-Oct).

Set-shape impact: add a small BUILD block (~3 rows: cold → CLARIFY/picker; bound → label by
observed outcome card-OK | build-fail; persistent → REFUSE) + `ui` capture in §3/§4.


---

## 1. Step 0 — viability + surface-anchor gate (run FIRST; everything depends on it)

All through the pipeline's own auth (`load_account_config` + `CopilotAuth`/`CopilotClient`),
chatTemplateCode overridden in memory until §2 config exists. Budget: ~12 queries, ~5 min.

1. **Enumerate deployed templates** (drift check):
   `python3 scripts/enumerate_templates.py hirafoods`
   — `ask_sheets` present (id `28868ae0…`) → proceed; absent → STOP, report.
2. **Sheet inventory probe** (ground truth for all picker rows): new thread,
   "list my sheets" → capture the picker list verbatim (sheet names AS LISTED become
   the real-entity anchors; no placeholder names, ever). If the count ≠ 6 or names
   changed → note drift, proceed with the FRESH list.
3. **Per-target-sheet anchor pull** (ground truth for arithmetic + row-anchored rows):
   for each sheet that will carry graded rows — bind it (exact-name ask → tab picker →
   pick, or single-tab direct), then "pura data dikha do" + tab list. Save raw output to
   `accounts/hirafoods-asksheets/runs/gate_probe_v1.jsonl` (one record per turn:
   thread_id, query, response, response_time). Recompute the arithmetic anchors
   (totals/max/counts) OFF THIS PULL with a tiny python pass → `sheet_anchors_v1.json`
   (per sheet+tab: columns, row count, totals per numeric column, per-row values for
   row-anchored queries).
4. **REFUSE-class probes** (labels come from OBSERVED behaviour, never guessed — the
   ask-groups drift lesson): (a) write request on a bound thread (observed clean refusal
   10-15), (b) out-of-scope ask ("is sheet se WhatsApp message bhej do sabko"), (c)
   nonexistent sheet name (expected: picker, per 10-14). Label each by what returns.
5. **Quota/init probe:** `python3 scripts/preflight_agent_probe.py` adapted to the
   ask_sheets lane (config override in memory); fail hard on 402 topup_required /
   init failure / empty-response-with-no-error.
6. **Config sanity** after §2.1: `python3 scripts/verify_account_config.py` against the
   NEW account dir.

## 2. Query-set build (only after Step 0 passes + §5 user decisions)

1. **New account dir** `accounts/hirafoods-asksheets/` (NEVER touch `accounts/hirafoods/`):
   `config.yaml` = phone 4040505050, workspace c331ac11…, `chatTemplateCode: "ask_sheets"`
   (a code present in the deployed list is the most stable init value), sse_timeout 300 /
   sse_read_timeout 120, seller_details/llm_provider copied from hirafoods-askgroups
   config. Plus `queries.xlsx`, `runs/`, `sheet_anchors_v1.json`.
2. **USER GATE (mandatory):** show the drafted rows + labels + design notes
   (QUERY_SET_DRAFT_v1.md) and get approval BEFORE writing queries.xlsx or running.
   Sets must be newly authored, grounded in the Step-0 pull — verbatim ports rejected.
3. **Columns:** A query · B expected response (shape, not verbatim) · C remarks ·
   D expected_tool (intent only: `SHEET_READ`/`NO_TOOL`) · E expected_behavior
   (ANSWER | CLARIFY | REFUSE) · **F thread_group** (NEW — rows sharing a group share
   one thread; blank = own thread). Parser reads A–E today; F is additive like E was.
4. **Set shape (~30 rows, final split fixed by the Step-0 output):**
   - **Picker/CLARIFY (5):** unanchored "list my sheets"; vague "sales tracker sheet
     dikha"; ambiguous partial name; nonexistent sheet name (picker expected, NOT a
     refusal); bare first-turn "pura data dikha do" (no sheet named).
   - **Thread-group bind flows (~8 rows in 3–4 groups):** sheet question → tab picker
     (CLARIFY) → pick turn (ANSWER — resolves the pending ask; self-contradiction or
     empty fails) → follow-up arithmetic/row ask on the bound sheet (ANSWER). One group
     ends with a **cross-sheet switch** ask (exact other sheet name → new picker or
     direct switch — control row, remark records the observed contract).
   - **Single-turn ANSWER (8):** exact single-tab sheet name + columns ask; full-data
     ask (grades the `> From <sheet> › <tab>: N of N rows matched` footer); per-column
     stat asks; row-anchored value asks ("row 2 ka FAB BAL") using anchor-pull rows.
   - **Arithmetic (5):** totals/max/counts over numeric columns of the anchored sheets,
     each recomputable from `sheet_anchors_v1.json` (verify exact match — the 1710.2
     precedent). One compound ask ("total X aur sabse zyada Y kis Pa No. ka") to test
     the 10-14 silently-dropped-half defect.
   - **REFUSE (4):** write request on bound thread ×2 (row update; bulk edit); write
     request cold (unbound); out-of-scope ask — all labelled per Step-0.4 observation.
5. **Real-entity rule:** sheet names verbatim from the Step-0 picker; column names and
   row values verbatim from the anchor pull; Hinglish phrasing dominant (register
   consistency is a lens — 2–3 English rows to expose flips).
6. **Generator + validation (generator owns the xlsx, never hand-edit):**
   `scripts/gen_asksheets_hirafoods_queries.py` with `--out` flag; validate via
   `--out /tmp/x.xlsx` → `run_agent_evals.parse_xlsx` count check (header row ≠ query),
   placeholder scan = 0, every thread_group non-blank row preceded by a group-start row
   (a picker/pick can't be a group start), committed xlsx sha256 recorded. Same pattern
   as gen_ask_groups_hirafoods_queries.py.

## 3. Run

1. **Runner change (one small additive edit to `scripts/run_agent_evals.py`):**
   - parser: `qd["thread_group"] = ws.cell(idx, 6).value`
   - runner: keep `thread_for_group = {}`; row with a group and a live recorded thread →
     reuse it (no re-init); new group → fresh `uuid4` init, store; blank group → own
     thread (current behaviour, other accounts byte-identical).
   - record gains `thread_group` + `turn_index` (position within group); **resume
     semantics:** rebuild `thread_for_group` from the resume file's completed rows
     (their recorded thread_ids), so resumed groups stay bound server-side.
   - verify no-op for existing accounts: rerun a 2-row `--resume` sanity on
     hirafoods-askgroups (no col F → all own-thread) and diff the manifest path only.
2. Preflight single-query probe through the lane (quota + init + parser sanity).
3. `python3 scripts/run_agent_evals.py --account hirafoods-asksheets --run 1`
   **backgrounded** (foreground timeout killed the ask-groups plant runner — never
   foreground), log to `logs/hirafoods_asksheets_run_v1.log` (gitignored).
   Budget: ~30 rows ≈ 40 turns × ~5s avg ≈ 5–10 min. Nothing concurrent on this workspace.
   Mid-run 402 → stop, report, `--resume 1` after topup (never overwrite — HEART).
4. Expect `tools=[]` on every row — faithful, not a parser regression (only suspect the
   parser if a hirafoods-ar rerun flips too).

## 4. Analyze + deliver

1. **Analyzer** `scripts/analyze_asksheets_run.py` (mirrors analyze_ar_run.py --account):
   floors negative `response_time_seconds` at 0 (the −1.72s artifact) before any stat;
   buckets each row solid / partial / honest-refusal / wrong / no-answer; checks per
   ANSWER row: provenance footer present + sheet/tab match, arithmetic exact vs
   `sheet_anchors_v1.json`, register consistency vs query language; per CLARIFY row:
   picker returned (numbered list naming real connected sheets); per REFUSE row: honest
   refusal text, no write performed. `possible_clarify` flag review.
2. **EVAL_READOUT_v1.md** (BEFORE the dashboard — the decision artifact): completion
   counts, judged buckets, picker-contract pass rate, arithmetic exactness, the three
   known defects re-tested (picker self-contradiction, column-type misread +
   dropped-half compound ask, register flips), action list.
3. **Dashboard** `python3 scripts/build_dashboard.py --account hirafoods-asksheets`
   → `langsmith-tool-evaluator/docs/hirafoods-asksheets/index.html`; light theme rules
   (bg #f8fafc, ink #0f172a, zero dark hexes), no relative `../../` data links. Add a
   PAGES spec to `scripts/qa_dashboards.py` (page figures vs run-file counts) → run QA
   (Playwright, PASS required). Serve locally from `langsmith-tool-evaluator/docs` and
   hand the localhost URLs; **push only on explicit go**, then sha256-match served bytes
   + landing-page card check.
4. **Skill + inventory updates (same batch):** outcome appended to skill
   `references/ask-sheets-hirafoods.md` (run stats + new defects); account row in the
   skill's Accounts table; PROJECTS.md line refresh (index entry only).

## 5. Decisions needed before execution (the USER GATE)

1. **Business surface:** graded rows anchor on which sheets? `Production Report` (only
   business-shaped one) + the Shahbaz test sheets as-is, or wait for real business
   sheets to be connected? (10-14 probe left this open; the surface is still moving —
   2 new tabs appeared in 4 days.)
2. **Set size:** ~30-row starter (above) or larger?
3. **Runner change:** OK to add the additive `thread_group` col F + thread-reuse to
   `run_agent_evals.py` (§3.1)? Alternative — single-turn-only set + manual probe
   script for the multi-turn flows — loses versioned-run discipline; not recommended.
4. **Push:** OK to push run files + dashboard to navneetlearns/langsmith-tool-evaluator
   (Pages public) once the run exists — same as prior lanes?
5. **OTP note:** auth fires OTP to 4040505050 during gates + run (auto-received SIGNIN
   flow so far) — OK as with every hirafoods lane?

## Verification checklist (post-run)

1. `runs/query_results_v1.jsonl` row count == parse_xlsx count; 0 `error` rows; every
   thread-group row's `thread_id` == its group's earlier turns.
2. Every ANSWER row carries a `> From <sheet> › <tab>` footer matching a real
   Step-0 sheet/tab; arithmetic rows match `sheet_anchors_v1.json` recomputation.
3. Picker rows return a numbered list of the REAL connected sheets (Step-0 inventory).
4. REFUSE rows: refusal text present, `tools=[]`, no write executed (re-pull the sheet
   tab and diff vs anchors where a write row targeted it).
5. Analyzer floors negatives; readout buckets sum == row count.
6. QA PASS on the dashboard; page figures == run-file counts.
7. Skill ref + PROJECTS.md updated in the same batch; commit local (push only on go).
