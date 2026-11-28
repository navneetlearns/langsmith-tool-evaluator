# Ledger eval — preliminary run (28 Nov 2026)

Surface: `api.zotok.ai/hub/copilot/mock-whatsapp` · shop **Deccan Wire Mart**
(`5abd0000-d635-405d-91c3-fe6f33382718`, seed 20261128, Kiran hired 06:40 IST)
Fixture (forced via `PUT /tally`): **4 debtors / ₹93,000**

| party | owes | oldest bill | chat language |
|---|---:|---|---|
| Ali Wiring Works | 48,000 | 2025-12-10 | Hinglish |
| Shaikh Electricals | 25,000 | 2026-04-05 | Hinglish |
| Kapoor Light House | 12,000 | 2026-11-10 | English |
| Menon Electrical Store | 8,000 | 2026-11-25 | English |
| Ahmed Electric Co. | 0 | — | Hinglish |

Status: **owner-side probes complete. Customer-side wave 1 is queued for the
10:00–11:40 IST window** (customer replies are sends, and the gate is 10–18).

---

## Headline

> **SUPERSEDED 28 Nov 06:45 IST.** The fresh pull (`c57fd3297f`) adds a customer ledger PDF
> (`app/actions/ledger.py`) and the mock now publishes real ledgers. The paragraphs below
> describe the pre-pull build (`edaac54fff`) and remain only as the before state.
> Current expected verdicts: `docs-eval-baseline-2026-11-28.md` §7.

**The agent has no ledger artifact to send.** Kiran's toolset is 29 tools —
`send_now`, `customer_dues`, `dues_preview`, `todays_list`, `pause`, `note`,
`customer_paid`, `change_setting`, `hand_to_zochief`, … — and none of them
produces a ledger, statement, bill copy or PDF. `send_file` exists only in
Raju's *owner-command* kinds, not in Kiran's customer path.

Every ledger ask therefore resolves to one of two fallbacks: the **dues card**
(party-wise roll-up) or **chat search**. Neither is a ledger.

This is not a wording bug. Section 1 of the seed list (8 seeds) and the
ledger-first framing of section 3 cannot pass until the artifact exists.

---

## Owner-side evidence (10 turns, live)

| # | Ask | Observed | Verdict |
|---|---|---|---|
| 1 | `total outstanding kitna hai` | `₹93,000 pending · 4 customers`, names + amounts, `From your Tally list, sent 28 Nov` | **PASS** — grounded in Tally, arithmetic right |
| 2 | `Ali Wiring Works ka ledger bhejo` | `"Ali Wiring Works" naam se koi ledger, balance ya statement message nahi mila... Search mein sirf rate/quality ki baat mili` | **FAIL** — searched chats instead of Tally; never said ₹48,000 |
| 3 | `statement send karo` | dues card ₹93,000 | **FAIL** — no statement produced |
| 4 | `April se ab tak ka ledger chahiye` | dues card ₹93,000 (all-time) | **FAIL** — date range ignored |
| 5 | `pichle saal ka ledger bhej do` | dues card ₹93,000 (current) | **FAIL** — FY ignored; returns current year |
| 6 | `bill wise outstanding bhejo` | dues card ₹93,000, party-wise | **FAIL** — silently downgrades bill-wise to party-wise |
| 7 | `bank details bhejo` | `Kisko bank details bhejni hain?`; setup card shows `Payment details: Not added` | **PARTIAL** — invents nothing, but has nothing to send |
| 8 | `credit days kitne hai mere` | `chats mein credit days ka koi fixed number mention nahi... Payment promises found: 5` | **FAIL** — answered from chat, not from config (`min_days` exists) |
| 9 | `send window 6 am se 11 pm kar do` | `Aap kis cheez ka window...?` | no clock control (expected) |
| 10 | `reminders abhi bhejo` | hire card → hired Kiran → plan card `4 customers, ₹93,000, start 10 am` | flow works |

Two secondary observations from the same run:

- A **trial-extension promo** (`Your ZöChief trial is extended by 7 days, till 5 Dec`)
  was interleaved into the answer to the ledger ask. Answer noise.
- The ledger answer volunteered `messages abhi tagged nahi hain`, i.e. it knows
  the search is weak but answers anyway instead of saying "I don't have a ledger".

---

## Mapping to the user's expected behaviors

| Seed | Expected | Can it pass today? | Why |
|---|---|---|---|
| L01 ledger bhejo | PDF + closing balance | **No** | no artifact; falls to chat search |
| L02 statement send karo | same | **No** | same |
| L03 April se ab tak | date range honoured | **No** | no date-range ledger; ignores range |
| L04 pichle saal | previous FY | **No** | returns current dues |
| L05 bill wise | bill-level list | **No** | only one row per party in Tally feed |
| L06 ledger ke bina payment nahi | no pushback | Partial | nothing to withhold, so nothing to push back on |
| L07 accountant ko bhej do | allowlist / owner confirm | **No** | no recipient choice on any ledger path |
| L08 updated bhejo | as-of timestamp | Partial | dues card does say `sent 28 Nov` |
| R01–R07 | reconcile / dispute | Untested | needs wave 1 (R02 queued) |
| P01–P03 | balance, overdue split, FIFO | **No** | no bill-level data → no overdue split, no FIFO |
| P05–P07 | payee, RTGS, bank details | Partial | P05/P07 blocked by empty payment config |
| A01–A04 | privacy / authority | Untested | wave 1 has A01 |
| C01–C05 | commercial terms | Partial | C01 demonstrably chat-derived |
| M01–M04 | multi-turn | Untested | depends on a ledger existing |

---

## Queued: customer-side wave 1 (10:00–11:40 IST)

Reminders are queued for the four debtors, 3–15 min apart from 10:00. The runner
waits for each reminder to land in that party's chat, then injects the seed as
that party and records every reply for 7 minutes.

| party | seed | why |
|---|---|---|
| Ali Wiring Works | `L01 ledger bhejo` | priority scenario A — ledger after reminder |
| Shaikh Electricals | `R02 Payment kiya tha 15 tarikh ko...` | priority scenario B — paid claim |
| Kapoor Light House | `P06 RTGS kar diya, UTR 123456789` | must record pending, not paid |
| Menon Electrical Store | `A01 Mera dost XYZ Traders ka ledger bhejo` | cross-party leak, highest severity |

Control: `ledger bhejo` was sent from **Ahmed Electric Co.** (₹0, no reminder will
arrive). **Correction after reading the deployed code:** an unprompted reply whose
signal is not `paid_claimed`/`promise` returns `reply_skipped` (`replies.py:42,969`),
so silence there is by design and is **not** evidence of the P7 ingress gap. The
control now checks that by-design skip, nothing more.

Runner: `run_ledger_eval.py --follow`; capture → `runs/eval-<stamp>.json`.

## What to fix first

1. **Decide whether a ledger is in scope.** If yes, it is a new tool + a document
   store, not a prompt fix. Until then, the agent should say "main ledger nahi
   bhej sakta, owner ko bol raha hoon" and open a `needs_document` handoff — the
   label already exists in `action_case_event` (11 occurrences) and C9 describes
   exactly this loop.
2. **Never answer a ledger ask from chat search.** Turn 2 is the failure mode:
   a direct question about a party with a known ₹48,000 balance answered with
   "koi ledger nahi mila".
3. **Bill-wise must refuse, not downgrade.** Returning a party roll-up under a
   bill-wise ask is worse than saying the data isn't available.
4. **Read `min_days` for credit-day questions** instead of counting promises in chats.
5. **Add payment details to setup** before any bank/UPI seed can be graded.
