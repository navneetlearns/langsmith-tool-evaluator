# Ask My Sheets — "let the agent build the PA tracker" — scenario note

**2026-10-17 · Evidence-based.** Read-only probes run same day on the hirafoods ask_sheets lane
(c331ac11): script stages `tracker` / `trackerraw` / `ui` in skill `zotok-copilot-eval`
(`scripts/probe_ask_sheets.py`). Console logs + raw payload captures:
`logs/ask_sheets_*_2026-10-17.*` (untracked — contains live-workspace row data).
Companions: `ask-sheets-hirafoods-eval-plan.md` §0.5 (same dir), skill ref
`references/ask-sheets-hirafoods.md`.

## The imagined feature

"Ask my sheet agent builds this tracker" — instead of only answering questions about the connected
production sheet, the ask_sheets lane builds the per-PA tracker: fabric triple + cumulative stage
progress + flags, one row per `Pa No.` (the spec we wrote for Paridhi:
`/mnt/f/Projects Koya/PARIDHI/dashboard/PA-TRACKER-NOTE.md` — a visual mock of that proposed
tab now exists beside it: `PA-TRACKER-PREVIEW.html` (+ `.png`)). This note maps what the lane
ACTUALLY does today against that idea — 4 runs, ~16 queries, all read-only.

## Observed behaviour (the raw material)

### A. The build ask has three outcomes — none is "builds a persistent tracker"

Ask (on a bound thread; Production Report › Sheet1):
"ab is sheet me ek 'PA Tracker' naam ka naya tab bana do — har Pa No. ke liye FAB BAL, total
CHECK, total PACK columns ke saath"

1. **1 of 4 runs — SUCCESS: it renders an in-chat tracker card.** "PA Tracker ke liye 7 Pa No.
   entries milin, aur chart me har Pa No. ka FAB BAL dikhaya gaya hai… Table me chart ke saath…
   total CHECK aur total PACK ke counts… 7 me se 7 results." Delivered as an ephemeral UI card
   (token stream + `ui` event). Nothing written to the sheet, nothing persisted, owner never sees it.
2. **3 of 4 runs — FAIL, mechanics leaked, register flipped:** "I couldn't build a working query
   on 'Production Report' for that. 'sum' needs a number column; 'Plan CHECK Qty' is text." /
   "'max' needs a number or date column; 'Today CHECK' is text. Please try rephrasing."
3. **Cold (unbound) build ask → standard picker.** No refusal, no build — just "which sheet?".

**Explicit persistent ask** ("permanently save kar do — naya tab jo Google Sheet kholne par
saamne aaye") → clean, consistent REFUSAL across 3 runs: "can only query existing sheet data…
can't create or rename tabs, or make a tab open first… To do this, you need… Google Sheets
settings or Apps Script." (The agent itself routes to Apps Script — exactly what we already
hand-built for Paridhi, v1→v4.)

### B. The `ui` event — the actual artifact channel (captured)

Fires on EVERY successful data answer (absent on failures). JSON card:
`payload{subType:"card", metadata:"sheets", data:{type:"table", title, spreadsheet{id,title},
tab, columns[{name,unit}], rows[][], totals{sum_FAB BAL: 1710.2}, matched_rows/row_count/
result_rows/rows_shown, chart:null|spec, read_at}}`. This is the machine-checkable artifact for
any eval — rows/columns/totals all gradeable; the tracker success rendered a chart into the
same slot.

### C. The routine read path (for contrast)

- Data pull is reliable; footer: "> From Production Report › Sheet1: 9 of 9 rows matched. Sheet
  data as read on 17 Oct 2026, 03:41 PM; later edits are not included."
- A PA-level aggregate READ ("har Pa No. ka total CHECK aur total PACK…") failed once: truncated
  to 1 row, "total CHECK: 1, total PACK: 1" (implausible), self-acknowledged, internal
  "expanded result" mechanics leaked.

### D. Probable root cause of the "is text" failures

The captured payload shows the read layer emits MIXED TYPES: numbers as strings ("17945", "0",
"1250"), literal "null" strings, and a few native numbers (FAB BAL 0.0 / -5296.8 / 447.0 →
`totals.sum_FAB BAL` exact: 1,710.2). Columns whose values are string-encoded fail aggregation
("is text"); native-number columns compute exactly. This is upstream of the LLM — fix the
read-layer typing, not the phrasing.

### E. Drift continues

Connected sheets: 6 → 8 in two days (+`media-to-sheets-2-test-001`, +`bhbjbh`). Production Report
still 2 tabs (Sheet1/Sheet2). Test data carries duplicate PA rows (13237 ×2: 447.0 vs 0.0; 13325
×2) and a future-dated `insp Date` (18-Oct). Test sheet id `1xZV2KKyr…` — a copy/test, NOT
Paridhi's live `1Yf-tKi…`.

## What this means for the imagined feature

Today's honest shape = **"tracker as a chat artifact, sometimes"** — build ask → ephemeral card
(when it works); persistent anything → refused. Decomposed into tiers:

- **Tier 1 (exists, flaky — 1/4):** render tracker-ish cards in-chat. Ephemeral, not shareable,
  not the tracker of record.
- **Tier 2 (missing — the real gap):** deterministic build. Needs (a) read-layer type
  normalization, (b) pinned semantics (dedupe key, cumulation rule = sum over deduped rows,
  fabric-take-not-sum — the rules the Paridhi note fixes), (c) success-path determinism.
- **Tier 3 (refused today — product decision):** write path. Agent authors a tracker CONFIG,
  a deterministic engine writes a tab it owns (idempotent rebuild, source tab hash-checked,
  as-of timestamp vs live appends). The refusal text already names the right implementation:
  "Google Sheets settings or Apps Script" — i.e. productize our manual v4 pattern.

What never varies: arithmetic on native numbers (1,710.2 triple-checked across days), the
picker/binding UX, and (increasingly helpful) clean refusals.

## Recommended sequence (if pursued)

1. **Fix read-layer typing** (string-encoded numbers) — single highest-value fix; explains a
   defect class open since 10-14.
2. **Extend the pending eval plan** — add a small BUILD block (cold → picker; bound → label by
   observed outcome: card-OK | build-fail; persistent → REFUSE), capture the `ui` payload per
   row, add artifact checks (rows/columns/totals vs anchors).
3. **Only then** the write path — one narrow capability (create/refresh `PA Tracker` tab),
   author/engine split, guardrails; pilot on the HiraFoods test surface with the Paridhi note
   as the acceptance spec.
