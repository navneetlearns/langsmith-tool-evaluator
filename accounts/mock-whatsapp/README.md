# Mock WhatsApp eval — accounts/mock-whatsapp

Part of the Copilot eval repo (`~/AgentWork/eval-dashboard`). Moved here 28 Nov 2026 from a
standalone `~/AgentWork/mock-wa-eval` folder, which should not have existed: the mock WhatsApp
surface is another Copilot eval surface, not its own project.

Layout in this folder:

- `mockwa.py` — stdlib client/CLI for the mock surface (sellers, tally, ledgers, chats, owner).
- `run_ledger_eval.py` — follow-mode runner (waits for a reminder, injects the seed, captures).
- `seeds-ledger.json` — 35 ledger/reconciliation/payment/authority/commercial seeds.
- `seeds-payments.json` — 40 payment seeds (already-paid text, screenshots, bank/UPI, combined).
- `docs-eval-baseline-2026-11-28.md` — deployed baseline; read before scoring.
- `report-ledger-eval-2026-11-28.md`, `report*.{html,png}` — pilot report artifacts.
- `owner_probe.py`, `owner_batch.py`, `probe_ledger.py` — one-off probes.
- `watch/` — copilot service watcher (repo + OpenAPI + health).
- `runs/` — raw captures.

QA docs, issue sheet and the flow reference stay in `/mnt/f/Product/zotok/Mock Whatsapp/`.

Driver for the ZoChief mock-WhatsApp collection agent
(`https://api.zotok.ai/hub/copilot/mock-whatsapp/ui`). Stdlib only.

`mockwa.py` is both a client class and a CLI. The mock key and tester name are
read from `MOCKWA_KEY` / `MOCKWA_TESTER` (defaults match the key captured in the
project HAR; rotate it there when the team rotates the key).

## Why this exists

The mock UI is a static SPA whose API is fully reachable without a browser. This
lets an eval create a shop, impose a known ledger, drive the owner and customer
chats, and record every reply with timings — instead of hand-testing the UI.

## Where this sits in the production flow

`/mnt/f/Product/zotok/Mock Whatsapp/collection-agent-flow.md` is the end-to-end map of the
worker this harness drives. What it changes for the harness:

- **The plan is built at 09:00 and auto-approves 30 min after the card is shown** unless the
  owner taps Rest. A run that never taps OK can still produce sends.
- **The gate window is 10–18 by default**, sends are 3–15 min apart, 1/day per customer, cap
  25/day. A "Send reminders" tap for 5 customers fans out over roughly an hour.
- **No wamid, no delivery receipt.** Grade from message text and timestamps; a `send_queue`
  state of "sent" is really "comm-v2 accepted" (`queued` in `effect_item`).
- **`CONSENT_V2` read-backs exist on mock sellers only**, so B11/C6 read-back cases are testing
  the mock-only path, not prod.
- **Customer replies** should reach `actions-replies-prod`; the mock's ingress is unconfirmed —
  this is the open question behind P7 (no reply before a reminder).

## API verified on 2026-11-24

```
GET    /sellers
POST   /sellers                       {business_type,sells,name,city,groups,dms,
                                       members_per_group,days,languages,seed}
GET    /sellers/{id}                  {seller,people,chats}
PUT    /sellers/{id}/tally            {rows:[{id,owes_rupees,oldest_bill}]}
POST   /sellers/{id}/groups           {name,members,staff}
POST   /sellers/{id}/retry
GET/POST /sellers/{id}/chats/{chat}/messages   {sender_id,text,quoted_id}
POST   /sellers/{id}/chats/{chat}/more         {instruction,lines}
GET/POST /sellers/{id}/zochief        {type,text,reply_to} | button_reply | list_reply
```

Headers on every call: `X-Mock-WhatsApp-Key`, `X-Tester`.

## CLI

```bash
python3 mockwa.py sellers
python3 mockwa.py show <seller_id>
python3 mockwa.py tally <seller_id> '[{"id":"...","owes_rupees":25000,"oldest_bill":"2026-10-10"}]'
python3 mockwa.py owner <seller_id> "send payment reminders"
python3 mockwa.py wait-owner <seller_id> 180
python3 mockwa.py tap <seller_id> <button_id> <title> <reply_to_message_id>
python3 mockwa.py cust <seller_id> <chat_id> <customer_id> "text"
python3 mockwa.py wait-chat <seller_id> <chat_id> 180
```

## Pilot sequence (works end to end, 24 Nov 2026)

1. `POST /sellers` with `groups=0, dms=5, seed=<fixed>` → 5 customers, 5 chats,
   ready in ~35 s.
2. `PUT /tally` with the A-suite fixture (25k/12k/8k/15k/0, oldest 45/40/35/10 d)
   → `{debtors:4, total_rupees:60000}`.
3. Owner: `send payment reminders` → consent card → tap Yes → name the worker →
   plan card → OK. Reminders are queued for the next 10 am window.
4. Grade owner answers live; the `See list` CTA is a landing page that must be
   rendered with a browser (plain curl gets 404).

## Facts that cost time to learn

- The agent's customer messages carry the **owner's** `sender_id`; use `source`
  ("sim" vs "tester") to tell them apart.
- Owner-chat bot messages have `mine:false`; taps come back as `mine:true`
  messages whose text is the button title.
- Message `at`/`sent_at` are UTC (`Z`); the product displays IST.
- `name` in POST /sellers is stored in `settings.name` but the generated seller
  gets an invented display name (24 Nov: "QA Hermes facts r1" → "Deccan Wire Mart").
- No API trigger or send log. The scheduler does run inside 10 am–6 pm IST: the
  morning list lands ~09:00, the run result ~10:25, and sends stagger through the
  window (25 Nov: sibling shops sent 10:00–10:56). The result card carries a
  "Send reminders" button, but there is still no clock override; day-rollover and
  evening cases cannot be run in one sitting. The refusal text says "past 10 pm".
  **3 Dec:** test controls add fast sends, any hours, send-all-now and a queue view, but
  customer **replies** are still delivered only 10:00–21:30 IST (`reply_opens`); outside
  that window they queue with `goes_at` at the next 10:00 and `send-now` does not move them.
- A seller with `groups=0, dms=N` yields exactly N customers, which makes a small
  controlled fixture possible; a seeded create is reproducible.

## Status

3 Dec 2026 — single-shop run (in progress). One shop only, per instruction:
`5abd0000-b3a8-4fd2-bb9d-87e18a39aee6` ("QA Single Shop 3 Dec"), 5 parties, ₹97,000, fast test
controls on. Reminders went at 05:49 IST; the photo path passed end-to-end (₹12,000 / UTR
123456789012 read, `inferred_payments` row, owner notified). Customer replies are hard-windowed
**10:00–21:30 IST** (`send_queue.reply_opens`) and `send-now` cannot move them; payment/bank-detail
intents produced **0 replies** across five parties, while ledger asks queued one canned line. Owner
balance passed; owner ledger/date/FY/bill-wise failed. Full write-up: `runs/RUN-2026-12-03.md` and
`/mnt/f/Product/zotok/Mock Whatsapp/ACTIONS-2026-12-03.md`. New scripts:
`setup_single_shop_2026-12-03.py`, `probe_single_2026-12-03.py`, `owner_single_2026-12-03.py`,
`run_one_shop_batch_2026-12-03.py`, `grade_batch_2026-12-03.py`; fixtures in `fixtures/`.
Systemd timer `mockwa-customer-20261203` runs the 32-seed payment batch at 10:13 IST.

28 Nov 2026 — ledger seed run (in progress). `seeds-ledger.json` carries the 35 ledger /
reconciliation / authority / commercial seeds with expected behaviour and gradable checks.
`docs-eval-baseline-2026-11-28.md` is the one to read first: deployed baseline at repo
`c57fd3297f` (fresh pull, 125 copilot commits after `edaac54fff`), live OpenAPI snapshot,
and what each seed will do against the shipped code.

The picture changed with the pull: **the customer ledger PDF now exists**
(`app/actions/ledger.py` — latest Tally tab, only his rows, refused when stale >7 days,
two parties on one contact, or the closing row does not reconcile; the message states the
as-of date but not the closing balance). Still missing vs the seed spec: date range, FY
selection, bill-wise ageing, and any recipient choice. The mock also gained real ledgers
(`GET/PUT …/ledgers`, opening + vouchers + closing), so bill-level fixtures are possible.

Owner-side probe (seller persona) ran on the fresh shop: balance aggregate correct; party
ledger ask answered from chat search; statement/date-range/FY/bill-wise all returned the
same party-wise dues card; credit days counted from chats; payment details empty.
`report-ledger-eval-2026-11-28.md` holds those results and is marked superseded where the
pull changed the picture.

Customer-side wave 1 (4 seeds, one per debtor) is queued by `run_ledger_eval.py --follow`
for the 10:00–11:40 IST gate; the Ahmed (₹0) control now tests the never-reminded PDF path,
not ingress. Raw captures land in `runs/`.

**Context check, 28 Nov 11:25 UTC (16:55 IST):** `runs/` is empty and no `run_ledger_eval.py`
process is alive, so wave 1 produced no capture. The shop and reminders are server-side, so
the sends may still have gone out without being recorded — confirming that needs a read of
the mock API (not done; no live calls in this pass). The payment corpus is still unrun: no
runner exists for it, and 20 of the 40 seeds need four shops or four days.

Pilot run 24 Nov 2026: 21 owner turns (16 graded probes), 4 of the 15 manual issues confirmed
fixed, 11 new findings. Full log and verdicts:
`/mnt/f/Product/zotok/Mock Whatsapp/pilot-2026-11-24.md`.
Surface map: `.../eval-context.md`.

25 Nov 10 am check (read-only): the scheduler fired on the pilot shop and sent 0 — correct,
because the saved >₹1L rule and Shaikh's hold excluded all four. Sibling mock shops show real
sends between 10:00 and 10:56 IST, so the job is healthy. The owner messages misreport it
("nobody is due today"; "Done. 4 not sent." with a garbled reason); A3–A7 remain unrun because
the fixture self-blocked. To repeat the check: GET the seller, `/zochief` and every chat, then
filter `at`/`sent_at` after the cutoff; the 10:25 bot message is the run result.

Issue tracker: `Mock WA Issues.xlsx` has 33 issues and a Status column (full observed/expected
text) — that is the issue list; 27–33 were added from the 26 Nov flow map. The action register for
that mapping is `/mnt/f/Product/zotok/Mock Whatsapp/ACTIONS-2026-11-26.md`. The work-items tracker carries only assigned work: 17 items
(11 from the 25 Nov review + 6 from 24 Nov) with Type / Owner / Priority / Status and the
review date in the Date column (24/25 Nov 2026) — `~/AgentWork/ZoChief_Work_Items.xlsx` and
Google Sheet `ZoChief_Work_Items` (two tabs: `Work Items`, `wishlist`; `@me` = Gopal; header
filters on both tabs). Rebuild/push with `~/AgentWork/_scripts/build_zochief_work_items.py`
and `push_zochief_work_items.py`. Sales follow-ups live in
`/mnt/f/Product/zotok/Sales & Customers/demo-requests-2026-11-25.md`.

**Task map (28 Nov):** the whole functional doc — the 26 Nov flow map plus the v2 dealer-journey deck —
is broken into 107 capability units scored at repo `c57fd3297f` and 61 agent-executable tasks with an
eval level each, in `/mnt/f/Product/zotok/Mock Whatsapp/payment-assistant-task-map.md` (§12 is the deck
delta; the machine-readable copy is `payment-assistant-tasks.json`). Two of its findings bear on this
harness directly: the mock's missing customer-image path blocks 20 of the 40 payment seeds (task PA-20),
and capacity is 5 reply seeds per shop per day, so a full corpus needs several shops or several days
(PA-23).

The eval gaps this project exposes map to the free session list in
`~/AgentWork/research/agent-evals-hamel-practitioner-series.md` (cold-start evals,
team-run evals, trace error analysis, data-question ceiling).

## Google Drive publication (2026-11-24)

The readable QA pack is in the fixed ZoChief Drive:

    Root   https://drive.google.com/drive/folders/1YDnd_p8KLK9NgfU1e8xJRMVb4btH-ZV4
    Index  https://docs.google.com/spreadsheets/d/1NBr7pnqgS-GBX_Ct1oBJA1JRZKGbDKD52UUko_kqR8c/edit

- `02_Internal/03_QA & Evaluations/Mock WhatsApp 2026-11` (`1E-PzvuEBxoh4e43IZMRp3xf2Ir_HWk4G`): test plan, eval context, pilot, report PDF.
- `.../Issue Log` (`106vZ1ePSbZgQdIS9kQH_F0CDctpdn_Gb`): QA issue sheet + raw issue Sheet.
- This folder remains the harness/working source; `mockwa.py`, report builders and raw JSON stay local.

## Watcher — no manual pulls before an eval (28 Nov 2026)

`watch/watch_copilot.py` tracks the copilot service on three signals and writes one digest:

- **repo** — GitHub API through the existing `gh` auth (`nitinmp/zono-monorepo`), so it works
  while the local clone is stale and does not need `git fetch` credentials. New commits under
  `apps/copilot`, files changed, and the eval-sensitive ones flagged (`replies.py`, `ledger.py`,
  `kiran_agent.py`, `payments.py`, `report.py`, `scripts/evals/`, reply tests).
- **spec** — live `/hub/copilot/openapi.json` vs the saved snapshot: paths and operations
  added, removed, changed.
- **health** — `/hub/copilot/health` status and latency.

Writes `watch/STATUS.md` every run, `watch/history/<stamp>.md` only when something changed.
Scheduled two ways: system cron `7 */6 * * *` (active) and Hermes job `2d4c18c6ae24`
(needs the gateway). Tool shortlist (oasdiff, openapi-changes, changedetection.io, Gatus,
ntfy) and the limits of each signal are in `watch/README.md`.

Example, first real detection (`--since edaac54fff`): 125 copilot commits, 131 files, and the
sensitive-file list including `actions/replies.py` and the new `actions/ledger.py`.

## Payment seeds (28 Nov 2026)

`seeds-payments.json` — 40 seeds for the payment-update half of the eval: 8 already-paid text
(B), 17 screenshot scenarios (C), 11 bank/UPI detail asks (D), 4 combined (E).

- **Runnable on the mock: 20** — B01–B08, D01–D11, E03.
- **Blocked: 20** — every C seed plus E01/E02/E04, because the mock has no customer image
  upload: `POST /chats/{chat}/messages` takes `sender_id/text/quoted_id` only, `/history` and
  `/more` are text-only, and media exists only on the owner chat. The product itself already
  handles `media_kind=image`, so this is a surface gap.
  **3 Dec: the image path is live (#23921)** — `image_b64` + `image_type` now accepted and read
  end-to-end; re-test all 20. The remaining payment-corpus blocker is the missing customer reply
  for paid-claim / payment-detail intents (issue 35).
- **Capacity:** one thank-you reply per party per day (`thank:<party>:<day>` dedupe), 5 parties
  per shop → 5 seeds/shop/day. The 20 runnable seeds need 4 shops or four days.
- **D seeds need a reminder first:** the payment-details branch requires `not unprompted`.
