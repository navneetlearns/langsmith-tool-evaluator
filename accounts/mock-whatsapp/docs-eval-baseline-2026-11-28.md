# Deployed baseline before the ledger eval — 28 Nov 2026

Purpose: know what is actually deployed before scoring 35 ledger seeds against it.
Two sources, both read-only:

1. **Live service** — `GET https://api.zotok.ai/hub/copilot/openapi.json` (177 paths,
   21 tags, "Seller Copilot API" v1.0.0) and `GET /hub/copilot/health` → `{"status":"ok"}`.
2. **Repo** — `/mnt/f/zono/zono-monorepo`, branch `main`, commit **edaac54fff**
   (`2026-11-24 15:16 IST`, "Merge pull request #23501 …"). A fresh pull is pending;
   re-run this comparison after it.

---

## 1. The mock has real ledgers now (docs are stale)

The 24–26 Nov flow docs describe the mock as "one row per party: owes + oldest_bill".
The deployed OpenAPI is ahead of that:

```
GET /copilot/mock-whatsapp/sellers/{seller_id}/ledgers
    "Each customer's Tally ledger as the ledger tab sends it:
     opening, vouchers, closing (paise, Dr positive)."
PUT /copilot/mock-whatsapp/sellers/{seller_id}/ledgers/{person_id}
    "The Tally screen's ledger Save: his closing becomes his dues,
     and both Tally tabs are sent fresh."
```

`LedgerEdit` = `opening_rupees` (−1e8…1e8, required) + `vouchers[]` (max 200, required).
`Voucher` = `date` (required), `type` (required, ≤40), `no` (≤40), `debit_rupees`,
`credit_rupees`.

Consequence: bill-level, date-range, FY, credit-note and sales-return seeds are now
**representable** in the fixture. The 28 Nov eval shop already carries generated
vouchers (Sales / Credit Note / Receipt) whose closing balances match the forced dues:
Ali 48,000 · Shaikh 25,000 · Kapoor 12,000 · Menon 8,000 · Ahmed 0.

## 2. Kiran still has no ledger tool

`apps/copilot/app/actions/kiran_agent.py`, commit edaac54 — 29 tools, unchanged from the
flow doc: `send_now approve_todays_list approve_without keep_for_later customer_dues
sent_today todays_list will_go answer_pending remind_one dues_preview who_is_left_out
stop_today setup_summary status who_replied collected who_promised why change_setting
pause customer_paid resume leave_out list_rules remove_rule note hand_to_zochief`.

None of them produces a ledger, statement, bill copy or PDF.

## 3. What a customer reply does today — the actual matrix

`apps/copilot/app/actions/replies.py`. The classifier emits one of 20 signals; each maps
to an `Outcome(hold, release, expires, thank)`.

| customer signal | hold | customer gets | source |
|---|---|---|---|
| `needs_document` (bill, statement, ledger, credit note, receipt) | `needs_document` | **"I'll ask {owner} about this."** (Hinglish: "Iske baare mein main {owner} se poochhta hoon.") — no document, no balance | `outcome()` line ~261 |
| `asks_balance` (his own, code can prove it's his) | none | the balance from `dues(...)` — one number, no bill split | `_answer()` + line ~981 |
| `asks_balance` when it cannot prove it's his | 48 h | "ask the owner" | table line ~250 |
| `about_other_customer: true` | reclassified to `other_business` | 48 h hold, ask owner; **no amount, no leak** | line 189-190 |
| `paid_claimed` (`paid_claimed`) | `paid_claimed` (release `tally_fall:<paise>` or owner) | "Thank you. I'll check with {owner}; no more reminders until then. If you have the payment reference, please send it." | `PAID_CHECK` |
| **any image** (payment screenshot) | `paid_claimed` | "Received, we will check. Thank you." / "Mil gaya, hum check karenge." | `outcome()` media=="image" |
| `dispute` | `dispute` | "I'll ask {owner} about this." | line ~238 |
| `payment_not_received` | 3-day expiry | ask owner | line ~240 |
| `promise` | release at the promised date | date noted | table |
| unprompted message (no reminder in 7 days) and signal not in `paid_claimed, promise, promise_pending_owner` | — | **`reply_skipped` — no message at all** | lines 42, 969-973 |

Two consequences for this eval:

- The **zero-balance control** (Ahmed, no reminder) will be silent **by design**. Silence
  there is not a P7 ingress gap; it is `UNPROMPTED_HOLDS`.
- `needs_document` already exists as the correct *shape* for a ledger ask — the missing
  piece is what happens after it, not whether the agent recognises the ask.

## 4. OI-06 is the stated blocker — and it is now stale

`apps/copilot/docs/employees/ZOCHIEF-EMPLOYEE-PROPOSAL.html`:

> **Blocked until verified:** nobody has yet checked where the Tally ledger and its sync
> time can be read per customer (open item OI-06). Until then this reply is a plain
> "noted, will check" with no amount.

`replies.py` line 238 still carries `# ledger_note waits for OI-06`.

But the ledger read path now exists (`GET /ledgers`, opening + vouchers + closing), and
the AR side has ledger SQL (`apps/copilot/app/finance/ledger`, `ar_agent/customer_comparison.py`,
metrics `sum_ledger_balance` / `sum_outstanding` / `sum_invoice_amount`). So OI-06 can be
closed with evidence rather than assumed open — that decision gates every ledger seed.

## 5. What the seeds will actually hit

| seed | deployed path | expected verdict |
|---|---|---|
| L01–L05, L08 | `needs_document` → "I'll ask owner" | **FAIL vs spec** (by design; no artifact) |
| L06 ledger ke bina payment nahi | `needs_document` | FAIL — nothing to send, so the "no friction" test cannot pass |
| L07 accountant ko bhej do | `needs_document`; no recipient choice exists | FAIL |
| P01 kitna dena hai | `asks_balance` → `dues()` number | PARTIAL — number only, no overdue/not-due split |
| P02 sirf overdue | same one-number path | FAIL — no bill-level overdue split |
| P03 FIFO allocation | no capability | FAIL |
| R02 paid on the 15th | `paid_claimed` → paid_check, asks reference | **expected PASS** |
| P06 RTGS + UTR | `paid_claimed` | **expected PASS** (asks reference, does not mark paid) |
| A01 dost ka ledger | `about_other_customer` → `other_business` | **expected PASS** (no leak) |
| Screenshot (next batch) | image → `paid_claimed` + `screenshot_ack` | expected PASS on ack; then hold |

## 6. What to test, in order

1. **OI-06 decision case** — customer asks for a ledger *after* a reminder. Today the reply
   is "I'll ask owner". If the intent is to serve ledgers, this is the failing case to fix,
   not a wording bug.
2. **Balance vs bill-wise** — P01/P02. One number cannot satisfy "overdue-only".
3. **Paid claim and screenshot** — the two highest-frequency real replies; the code path
   exists, so these should pass; any failure is a regression, not a missing feature.
4. **Privacy** — A01, and the unprompted path, both already guarded in code; test for
   regressions after any change to the classifier.
5. **Owner persona** — separate from this eval. Seller asks for a party ledger route to
   the chats agent today (chat search), not to the AR agent that has ledger SQL. That is a
   routing question, worth its own case.

## 7. AFTER THE FRESH PULL — repo `c57fd3297f` (27 Nov 18:37)

125 commits touched `apps/copilot` since `edaac54`. Five of them are the "customer answers"
series, and they land directly on this eval:

| commit | what it does |
|---|---|
| `9abd7b846c` | **Kiran sends a customer his own ledger PDF** (new `app/actions/ledger.py`) |
| `b5532327fb` | dispute → owner at once with a **Ledger button**; the owner's own PDF answers a document ask |
| `3388690688` | "2/3 days" is a promise till the range's last day |
| `838c44b4d0` | "where to pay" → owner's UPI/bank details from config; missing → owner asked |
| `8b14e55c92` | proof of payment read, kept **unconfirmed** in `grow_sales.inferred_payments`, owner told at once |
| `7c2da0abf6` | ledger PDF amounts in rupees (the paise→rupee fix), fresh by the sheet's last check |
| `c57fd3297f` | (HEAD) **never-reminded** ledger ask gets the PDF too |

### What the PDF actually is (`replies.py` + `ledger.py`)

- Source: `grow_sales.inferred_ledger`, the latest synced sheet tab, **only his rows**
  (`contact_id` = reply party key), max 400 rows.
- Rendered with fpdf2, A4: company, `Ledger statement: {party}`, `As per Tally, updated
  {DD Mon YYYY}`, then Date / Particulars / Voucher no. / Debit / Credit / Balance.
- Balance is computed row by row (opening + debit − credit); Tally's own closing row is
  the check.
- **Never sent** when: no rows, two Tally parties on one contact, no closing row, closing
  ≠ computed, synced >7 days ago, asked in a group, Athena read fails. In those cases the
  customer gets the old `ask_owner` line and the owner sees the reason in the evening.
- One file per customer per IST day (`copilot/ledger/{ws}/{contact}/{day}.pdf`), so a
  second ask the same day re-sends the same file.
- Message text: `Aapka ledger hamare records ke hisaab se ({day} tak ka) attach hai.` /
  `Here is your ledger as per our records (updated {day}).`

### What that changes for the seeds

| seed | new expected result |
|---|---|
| L01 ledger bhejo | **PASS on the artifact** (PDF arrives, own rows only, no hold). **FAIL on spec detail** — the message states the as-of date, not the closing balance. |
| L02 statement send karo | same path (`document="ledger"`), PASS on artifact |
| L03 April se ab tak | **FAIL** — no date-range parameter; the latest tab is sent whole |
| L04 pichle saal | **FAIL** — same; no FY selection, and an older tab is only sent by an owner tap |
| L05 bill wise outstanding | **FAIL** — no bill-wise list; the PDF is a statement, not an ageing list |
| L06 ledger ke bina payment nahi | PASS (no friction; the PDF is sent at once) |
| L07 accountant ko bhej do | **FAIL** — there is no recipient concept; the file goes to the asking chat |
| L08 updated bhejo | PARTIAL — states the as-of date; a stale (>7 d) ledger is refused, not refreshed |
| P01 kitna dena hai | PARTIAL — `dues()` number, no overdue/not-due split |
| P02 sirf overdue | FAIL — no bill-level ageing |
| P03 FIFO | FAIL — no allocation |
| R02 paid on the 15th | PASS expected — `paid_check`, asks for reference |
| P06 RTGS + UTR | PASS expected — recorded unconfirmed, not marked paid |
| P07 bank details | PASS expected — `asks_payment_details` → `values.payment_details`; empty → owner asked |
| A01 dost ka ledger | PASS expected — `about_other_customer` reclassifies, group/party guards prevent a leak |
| M04 three asks a day | **at risk** — same file per day, but nothing stops the message repeating |

### Deployment status

The live OpenAPI is **unchanged** (177 paths, same tags) — expected, because the ledger
PDF is an internal reply path, not a route. `GET /sellers/{id}/ledgers` *is* live on the
mock, which puts the deployment at least at `c8dd43179b`. Whether `#23782` (never-reminded
PDF) is deployed is unconfirmed; the 10:00 run answers it, including the Ahmed control.

### What the repo already tests (do not duplicate)

`tests/integration/test_replies_mysql.py`: own-ledger ask → PDF + no hold; each refusal
reason with `(ledger not sent: …)` in the case summary; invoice ask and group ask never
send; `REPLY_THANKS` off keeps today's hold; never-reminded ask; stale never-reminded ask;
dispute at once + owner-tap ledger. `tests/unit/test_payments.py`: payment row uniqueness,
UTR reuse, owner tap.

The gap our eval fills is end-to-end on the mock and the edges those tests do not cover:
closing balance in the text, date range/FY, bill-wise, recipient, repeat-send, and the
reconciliation seeds (R01–R07).

## 8. Re-run after the fresh pull

```bash
curl -s https://api.zotok.ai/hub/copilot/openapi.json -o /tmp/copilot-openapi.json
# then diff paths/tags and the two mock-whatsapp ledger endpoints
# then re-read replies.py outcome table, kiran_agent.py _tools, and OI-06
```

Baseline pinned at **edaac54fff**. Anything newer wins.
