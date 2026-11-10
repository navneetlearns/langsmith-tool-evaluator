# Finance Agent Memory Design — Clarify Ledger + Metric Wiki

Design doc 2026-11-09. Status: **PROPOSED — not approved**. Docs only: no code, no API
calls, no prompt changes. Companion to `memory-layer-design.md` (2026-09-29, PROPOSED) and
`agent-eval-strategy.md` (four-agent model, delta-vs-baseline gating). Scope: the ZoChief
**finance agent** (`chatTemplateCode: finance` → `financial_search` → `finance_agent`).

Evidence sources: Anthropic Research, "The components of agent memory" (the article), and
the Claude Cookbook "Dreaming with a dynamic workflow" (Brad Abrams, published 2026-11-02).
Exact figures from both are quoted in §2; the article's prose omits the CL-Bench scores
("a noticeable boost"), so only the text-quoted numbers are used here.

Rev 2, 2026-11-10: added §2.3 (independent CL-Bench paper), §2.4 (practitioner reception
and risk notes), guardrail 6 (memory as untrusted input), the three-arm control in §6, and
the new sources in §10. Docs only; the design and its gates are unchanged.

## 1. Problem

The finance agent's correctness is frozen into the system: the 34-metric gold-SQL
catalogue, guardrails, refusal boundaries. It has no runtime learning. The eval harness
labels failures offline (`accounts/finance/EVAL_READOUT_v2.md`), but nothing feeds them
back. Two consequences visible in the runs:

- **Clarify is the weak surface.** Of the user's 30 CFO questions (labels ANSWER 9 /
  CLARIFY 12 / REFUSE 9), v2 answered 20, parked 5 in clarify, and had 0 errors. The
  clarify parks and the term→metric disambiguation are the recurring defect class; the
  ANSWER path is comparatively healthy.
- **A wrong reading is sticky.** Once a vague term ("dues", "outstanding") is bound to
  one metric reading, every later session inherits it. There is no mechanism that checks
  the binding against what actually happened in the turn.

`memory-layer-design.md` proposed a Reflexion-style lesson store. This doc keeps that
skeleton and corrects three of its choices using measured results (§3), then narrows the
first deployment to the one surface where the evidence says memory pays: clarify quality.

## 2. Source evidence (what was actually measured)

### 2.1 Anthropic Research — "The components of agent memory"

Three components: **memory notes** written in-session, **dreaming** (offline consolidation
over transcripts), and **memory representations** (wikis). Boundaries: memory excludes
weight updates, in-context learning and compaction.

Numbers quoted in the text:

- Salience: at ~10,000 Pokémon steps, Sonnet 3.7 wrote 413 memory files across 225 folders
  and earned 1 badge; Fable 5 wrote 9 files in 2 folders plus a `global.md` dashboard and
  earned 4. Opus 5.5 beat the game with a small, rewritten note folder. Sonnet 3.7 spent
  17 consecutive steps churning files (6 created, 9 deleted) and took no game actions.
- What to store: anything readable off the screen every turn (money, map position) is
  redundant. Strategy, plans and tested rules exist only if written down.
- Learning loop (CL-Bench 1.0): Sonnet 4.6 = scattered untested guesses; Opus 4.7 = one
  consolidated doc with checked/unconfirmed marks; Sonnet 5 = confirmed answers plus
  corrections; Opus 5 first closed the loop (rule + how it knew + trap warnings).
- Steering: a fixed rule "record only failures" cost both Opus 5 and Opus 4.7 most of
  their memory gain. Telling models what memory is FOR, not HOW to use it, won. Prompting
  Sonnet 4.6 to read memory first and test theories nearly doubled its score; Sonnet 5
  did it unprompted 9/10 times vs <half for 4.6.
- Dreaming corrects drift: a wrong note ("PokéCenter is east") sent Claude over a one-way
  ledge 3 times; it gave up and never reached Cerulean City. Dreaming checked the note
  against the transcript, caught the error, rewrote it, and the run succeeded.
- Wiki representation (Stainless corpus: 350,000 files, ~420M tokens, 25 questions):
  2 dreaming sessions → 13% of graded criteria; 128 sessions → 48%. Wiki alone 48%;
  search alone 53%; search + wiki 54% → 61% as the wiki grew, ~20,000 tokens saved per
  question.
- Null results: no gain where one document answers the question; one wiki grew larger
  than the source corpus (Borges's 1:1 map) and abstracted nothing.
- Hierarchy: injected notes cost tokens every session and a wrong note reaches every
  session. Claude Code auto memory loads only the first 200 lines / 25 KB of MEMORY.md as
  an index, not content.
- Contract wiki: parallel agents overwriting a shared terms table produced a brief with
  41 of 57 facts (72%). Reflection rewrote the instructions; one page per contract, one
  agent each, terms quoted verbatim → 100% of criteria. A second dreaming pass repointed
  9 broken links and added 3 pages, including an index.

### 2.2 Claude Cookbook — "Dreaming with a dynamic workflow" (2026-11-02)

A build-your-own version of the Managed Agents "Dreams" preview: export finished sessions
as transcript files, run a dynamic workflow, write a wiki-style memory store that future
sessions mount read-only, schedule nightly from cron.

Architecture:

- **Lead agent** (`memory-distiller`, Sonnet 5.5): read + glob only; never reads a
  transcript, never edits memory. Writes and starts the workflow, returns one JSON line:
  `{inputs_expected, inputs_processed, failures[], organized, index_entries, changes[]}`.
- **Analyzer** (`transcript-analyzer`, Haiku 5.5): one per transcript, groups of ~20.
  Five file tools only (read/write/edit/glob/grep), no shell, empty network allowlist.
  Reads its transcript in full, verifies existing memory against it, enriches, organizes.
- **Organizer** (`memory-organizer`, Haiku 5.5): runs once after all analyzers. Merges
  duplicates, fixes links, completes `_index.md`. No delete/move tool: retire a file by
  replacing it with `MOVED TO [[slug]]`; rename by writing the new path and leaving a
  stub. Never invents or deletes facts.

Store contract: Markdown files with YAML frontmatter (`name` slug == filename stem,
`description`, optional `metadata`); `[[slug]]` wikilinks; `_index.md` one line per file
under `## <domain>` headings; files capped at 100 KB; facts dated and superseded rather
than duplicated; conflicts marked `CONFLICT: <source A, date> says X; <source B, date>
says Y` instead of guessed; uncertain-but-confident claims downgraded; current
understanding written as plain statements, not session narration.

Cost and limits (exact, from the run output):

- 11 example transcripts, 283 KB: **$0.36** list price, ~2.5 minutes; estimate $0.29;
  127 model requests, 0 at long-context rates. Split: distiller $0.17 (150,865 in / 3,826
  out), analyzers $0.16 (11 threads, 3,092,530 in / 91,656 out), organizer $0.03
  (789,004 in / 25,449 out). Analyzer input is mostly cache reads at 1/10 input price.
- 50 long transcripts (~12 MB): ~**$8** and ~10 minutes with the four cost settings vs
  ~$10 and ~9 minutes without. Settings: grouping sentence in the workflow message, a
  fewer-turns section in the analyzer prompt, plain-text transcripts, Haiku organizer.
  Fact retention on a fixed list was about the same both ways.
- Limits: 500 files per session mount; 64 concurrent threads per workflow run; batches
  beyond that run sequentially or into the same store.
- Injection: the store mounts read-only; optional mount instructions are added to the
  system prompt and capped at **4,096 characters**. `_index.md` is the natural choice,
  but a growing store outgrows the cap.
- Security: transcripts, memory files and run results are data, never instructions; no
  shell anywhere; secrets never copied (credentials by name only); each write is a memory
  version kept 30 days; the dreaming session is the only read-write mount.
- Coverage is asserted in code: cleanup stops with an error if any transcript was not
  analyzed, a run did not complete, or the organizer did not finish.
- Nightly cron at 1 AM exports sessions created since the last run start; only finished
  (idle/terminated) sessions; a failed night keeps its window and retries; no review by
  default, so a bad transcript can reach the agent the next morning.

### 2.3 Independent benchmark context — CL-Bench paper (rev 2)

The post draws its learning-loop evidence from CL-Bench 1.0's database task. The benchmark's
own paper (Asawa et al., arXiv 2606.05661, Jun 2026; six expert-validated domains) is more
pessimistic: agents overfit immediate observations and fail to reuse knowledge across
instances; dedicated memory systems do NOT fix this, and naive in-context learning
outperformed systems built for memory management. Gains over stateless baselines are modest.

Read together: memory pays on tasks with learnable latent structure when the model writes
verified rules (Anthropic's selected task); it is not a general continual-learning fix. This
does not change the narrow scope here — term→metric clarify bindings are exactly a recurring
latent structure — but it sets the bar in §6: a stateless control and a gain metric, never
absolute scores alone.

### 2.4 Practitioner reception and risk notes (rev 2)

- Reception (HN 187 pts / 103 comments; daily.dev aggregate, 84 comments, ~20% positive /
  30% mixed / 50% skeptical): dominant critiques are that "dreaming" anthropomorphizes, that
  notes are markdown injected into context and often ignored, that writes duplicate, and
  that users disable auto-memory and prune most of what it writes. Defenders credit the
  empirical evidence at scale and the "purpose, not procedure" rule.
- Security: Anthropic's docs warn that a read-write memory store can be written by
  untrusted input (prompt injection) and later read as trusted; read-only mounts are
  recommended. Dreaming makes persistence subtler because consolidation can launder an
  injected claim.
- Known failure modes from the post: a wrong note rides into every session that loads it;
  a wiki can outgrow its source (Borges); the injected layer costs tokens every session and
  longer instruction files reduce adherence.

## 3. What changes in `memory-layer-design.md`

The Reflexion loop, lesson store shape, per-workspace isolation, expiry, kill switch and
delta gating all stay. Three corrections:

1. **Failure-only writing is harmful.** `memory-layer-design.md` §4.1 fires the reflection
   writer only after a flagged failing turn. Anthropic measured that a "record only
   failures" rule destroyed most of the memory benefit for Opus 5 and Opus 4.7. Capture
   validated successes too: a clarify that resumed with option X, a refusal that a rephrase
   recovered, a term→metric binding the user confirmed. For finance, the successful
   disambiguation is the highest-value note class.
2. **A lesson must be verified, not just diagnosed.** The §4.1 writer produces a lesson
   with no evidence check; that is the shape that produced the wrong PokéCenter note. The
   cookbook's analyzer rule is the missing leg: if the transcript contradicts the claim,
   fix it; if the claim is confident but the source was ambiguous, downgrade it; if a
   different transcript might support it, leave it.
3. **Add a representation layer, not just flat lessons.** A cap-5 recency list cannot
   route a 34-metric catalogue. The article's wiki result (87% vs 73% on cross-document
   questions; 54%→61% for wiki + search) argues for a small per-workspace wiki with an
   index. The null result bounds it: no gain where a single document answers the question,
   so no wiki over ledger rows.

Ordering also changes: `memory-layer-design.md` §7 puts finance last ("most constrained,
least to gain"). This doc puts finance FIRST for the narrow scope (clarify ledger + metric
wiki at the classify gate) and keeps AR/ask-groups for the broader dreaming loop — because
term→metric disambiguation is exactly where the finance agent parks questions.

## 4. Reference case — Ask Groups Agent (ZoChief)

The Ask Groups Agent is the "before" state and supplies three lessons
(`~/AgentWork/seller-copilot/agent-profiles/ask-groups-agent.md` + trace notes):

- **Per-turn context is not memory.** Its parse node builds `memory` = group inventory
  (570 groups) + date window, session-local. "How many groups i have" falls back to the
  intro even though the count is in its own context. A representation layer (an index
  page) beats re-deriving facts every turn.
- **Coverage caveats are validated rules.** It recomputes and re-warns the same facts each
  turn (6,949 / 8,906 in-window messages untagged; Koya tagged window 25-26 Sep only while
  August data exists raw). Those are dated rules that belong in the wiki with an expiry
  tied to the backfill — `memory-layer-design.md` §5.3 already requires the expiry.
- **Evidence discipline is the trust contract.** Every number carries `evidence_sids` and
  a method note ("read from 200 of 848"). Finance memory must do the same: every
  memory-derived statement cites its source turn (`source_turn` already exists in the
  lesson schema).

## 5. Design

### 5.1 Layer 0 — frozen semantics (no memory)

The 34-metric gold catalogue, prohibited tables (`customer_summary` banned for 4 metrics,
~2.5x overstated), money = raw paise /100, ageing = upper bound. Memory may change WHICH
metric or WHICH clarify option is chosen. It may never change the SQL, the numbers, a
guardrail, or a refusal boundary. The catalogue wins; memory yields.

### 5.2 Layer 1 — clarify ledger (write path)

One async post-turn write, never in the response path (latency budget: v2 median 21.4s,
max 30.7s). Fires on:

- a clarify resume — the term, the option chosen, the metric it mapped to;
- a refusal followed by a rephrase that was answered;
- a user correction of a reading ("no, dues means PAB balance").

Note shape: `workspace_id | term | chosen reading / metric | source_turn | confidence |
created_at | expires_at`. Not failure-only. Example: "dues" → reconciled PAB balance, not
invoice ageing (workspace X, turn T, 0.9, 30d).

Open question from `memory-layer-design.md` §9 still applies: whether the clarify resume
re-runs the classifier. If it does not, the write path hooks the RESUME event, not the
classify turn. Resolve before implementation.

### 5.3 Layer 2 — dream pass (offline, gated)

A background job over stored finance traces (the `trace-*.json` exports already exist),
plus eval run files. It runs after the response, ideally nightly or weekly per workspace:

1. Validate every active note against the turn it came from: did the user resume with that
   option? did the rephrase get answered?
2. Rewrite, downgrade or expire notes that fail validation.
3. Rebuild/repair the metric wiki pages and `_index.md` from the catalogue + real clarify
   history. The pass may reorganize and link; it may never re-derive a number.

Coverage assertion in code: every trace intended for the pass must be marked processed;
a partial run is a failure, not a success (same discipline as the extraction pipeline's
`__msgId` coverage check).

### 5.4 Layer 3 — per-workspace metric wiki

12-15 pages for the 34 metrics, one page per family:

- gold SQL id, money unit (/100), prohibited tables;
- ambiguity readings and the clarify options that worked;
- 1-2 real query examples;
- known traps (e.g. `customer_summary` prohibited for 4 metrics; ageing = upper bound);
- dated verification notes ("verified against turn T on 2026-11-09") and staleness.

`_index.md` at the root: one line per page ("[[slug]] — one sentence"), grouped under
`##` headings. The injected layer is this index, not the pages.

### 5.5 Injection

- **Classify gate:** `_index.md` (capped at 4,096 characters) + up to 5 active notes
  (~200 tokens each).
- **Answer path:** nothing. Memory never reaches the SQL author/verify pipeline.
- Hard rule: memory can only affect metric selection or clarify options, never values.

### 5.6 Store contract

Per workspace; Markdown pages with frontmatter (`name`, `description`, `metadata`);
`[[slug]]` links; 100 KB page cap; conflicts marked, never guessed; no secrets; every
write versioned and auditable; read-only mount for the agent, read-write only in the dream
pass. A `memory_on` flag per workspace/agent is the kill switch.

### 5.7 Guardrails

1. Only the dream job writes notes; the agent never does.
2. Per-workspace isolation; no cross-tenant bleed.
3. Expiry + cap (default TTL: 30d workspace notes, 7d thread notes — revisable).
4. Catalogue/guardrail supremacy; a contradicting note yields and is flagged.
5. Audit section in every eval run: notes injected, which fired, verdicts.
6. Memory is untrusted input: notes are data, never instructions; injected content cannot
   override the catalogue or guardrails, and consumers mount the store read-only.

## 6. Eval plan (ON vs OFF)

Baseline: the user's 30 CFO questions (ANSWER 9 / CLARIFY 12 / REFUSE 9). v2 state:
20 answered, 5 clarify parks, 0 errors, median 21.4s / max 30.7s; known regression:
literal "[unverified]" 2→48 across 15 answers.

Control (rev 2): because CL-Bench's own paper found dedicated memory systems can underperform
naive ICL, run three arms — stateless (v2), naive-ICL-style (the same reference/lesson text
appended to the prompt with no dream pass), and the full design. Report the gain versus the
stateless arm; absolute scores are not evidence of learning.

Run the same set, same workspace, memory ON vs OFF. Endpoints:

- park rate on the 12 CLARIFY questions (v2 = 5 parks) — primary;
- resume-same-option rate (proves the note was right, not merely plausible);
- refusal→rephrase recovery count;
- repeated near-dup asks within N days (existing proxy);
- tokens injected per question (cookbook/article anchor: wiki + search saved ~20k tokens
  per question);
- latency delta (injection adds prompt tokens).

Expected shape, stated honestly: near-zero delta on the 9 ANSWER questions (single-metric,
directly retrievable — the article's no-gain case). The gain must show on the 12 CLARIFY.
If the CLARIFY delta is not positive, memory stays OFF for finance.

## 7. Cost and cadence

Using the cookbook's measured unit cost: ~$8 per 50 long transcripts (~12 MB) per dream at
list price. A nightly pass per workspace is ~$240/month, which is real money at tenant
scale. Recommended cadence for v1:

- run the dream only on workspaces with flagged turns (clarify park, repeat ask, refusal
  rephrase), weekly;
- or trigger after a new clarify failure;
- keep the full nightly only for a pilot workspace during the eval.

No code estimate here; cost is dominated by analyzer input tokens, and the cookbook's
cache-read observation (most input is cached at 1/10 price) applies to trace re-reads only
if the same trace is re-processed.

## 8. Non-goals / do not copy

- No wiki over ledger rows: numbers change daily and one query retrieves them (Borges
  failure).
- No injection beyond the index: the 4,096-character cap is real; the classify gate
  already holds 34 metrics.
- No "only failures" rule: measured to destroy the benefit.
- No nightly-by-default across all tenants: cost and blast radius.
- No memory in the answer path: it would let a stale note influence numbers.
- No cross-workspace store: the cookbook's one-store assumption is the piece not to port.
- No Managed Agents dependency: the cookbook is Claude-specific; this design ports the
  architecture (roles, store contract, coverage assertion) to the existing LangGraph +
  MySQL/OpenSearch stack.

## 9. Decision gates (user to confirm)

1. Scope: finance first for clarify ledger + metric wiki, AR/ask-groups later for the
   broader dream loop? (recommended)
2. Write path hook: clarify RESUME event (if the classifier does not re-run) — confirm.
3. TTL defaults: 30d workspace / 7d thread?
4. Dream cadence: weekly + failure-triggered for flagged workspaces, nightly only for one
   pilot?
5. Who reviews injected notes before they take effect — auto above confidence X, else
   queue?

## 10. Sources

- Anthropic Research, "The components of agent memory":
  https://www.anthropic.com/research/components-of-agent-memory
- Claude Cookbook, "Dreaming with a dynamic workflow", Brad Abrams, 2026-11-02:
  https://platform.claude.com/cookbook/managed-agents-cma-dreaming-with-a-dynamic-workflow
- Claude Dreams API docs (research preview): https://platform.claude.com/docs/en/managed-agents/dreams
- CL-Bench paper (independent counter-evidence), arXiv 2606.05661, Jun 2026:
  https://arxiv.org/abs/2606.05661
- Follow-up research note (article + reception + risks):
  `~/AgentWork/research/anthropic-agent-memory-dreaming.md`
- Reception threads: https://news.ycombinator.com/item?id=50402212 ;
  https://daily.dev/posts/the-components-of-agent-memory-znmbyqhjz
- `memory-layer-design.md` (2026-09-29, PROPOSED) — Reflexion skeleton, guardrails, gates.
- `agent-eval-strategy.md` — four-agent model, delta gating, G5 closed loop.
- `reflexion-vs-copilot-analysis.md` — the runtime-learning gap.
- `../seller-copilot/agent-profiles/finance-agent.md` and `ask-groups-agent.md` — agent
  contracts and the reference case.
- `accounts/finance/EVAL_READOUT_v2.md` + `runs/v2/` — baseline numbers.
