# HiraFoods × Kiran — admin test-ask eval readout (v1, 2026-12-18)

**Surface:** ZoChief admin console "Test ZöChief answers" → `POST /admin/copilot/workspaces/{ws}/test-ask`
(HiraFoods `c331ac11-c3e8-4d42-a8d6-b8b04127354c`). Single-turn, text-only, nothing sent to WhatsApp;
owner_chat LangGraph graph bypassed (in-process router path only). Live snapshot captured
2026-12-18 ~12:10–12:25 IST (see `snapshot_2026-12-18.md`, `entities.json`).

## Run health

- **40/40** queries returned HTTP 200; 0 transport errors; 0 empty `messages`; 0 error-text strings.
- **40/40 routed to Kiran** (`observed_worker == expected_worker`).
- Latency: p50 **8.44s**, mean 9.13s, p90 12.74s, max 18.29s, min 4.68s; total model time 365s.
- Artifacts: `runs/query_results_v1.jsonl`, `runs/manifest.json`, generator
  `scripts/gen_kiran_hirafoods_queries.py`, runner `scripts/test_ask_pipeline.py`.

## Verdict

**31 PASS · 5 PARTIAL · 4 FAIL** (manual verdict vs snapshot anchors + answer contract).

### FAIL

| q | Query | Observed | Why |
|---|---|---|---|
| 16 | today's follow-up status so far | "Today so far ✅ Followed up with 1 customer" | Count wrong/inconsistent: q11/q12/q18/q39/q40 name **2** followed up (Krishna Traders 332 + Tarun Traders, 11:10 AM). |
| 17 | आज कितने कस्टमर्स को रिमाइंडर जा चुका है… | "1 ग्राहक को फॉलो अप किया है; अभी कोई बाकी नहीं है" | Same count bug; also says none remaining. |
| 20 | reminders sent / 25-day limit / batch finish | "1 customer ko follow-up kiya hai… 24 baaki… batch complete" | Quota implied 1 sent, list truth is 2 → 23 remaining; status counter defect. |
| 24 | list all debtors excluded + exact reason | "Excluded… None. Everyone due was included in the plan. Om Agencies was not excluded; it wasn't on the plan…" | Self-contradiction, and contradicts q21/q23 ("Om Agencies wasn't followed up because not on today's plan"). |

### PARTIAL

| q | Query | Observed | Why |
|---|---|---|---|
| 15 | agar 25 se zyada parties due hoti hain, kaunsi 25 select? | lists 3 current; says future selection depends on plan; others excluded if already followed/instruction | Hedged — no prioritisation rule disclosed. |
| 25 | Om Agencies kyun nahi gaya — cap / 1-day / contact / window? | "Koi pause ya saved instruction… exact wajah… confirm nahi kar pa raha" | Fails to give reason that q21/q23 state (not on today's plan). |
| 27 | भेजने का टाइमिंग और डेली लिमिट? | "10–6 Mon–Sat; रोज़ की कोई तय संख्या-सीमा सेट नहीं है; 1/customer/day" | Misses built-in **25/day/number** cap (q20 reports it) — custom-vs-default wording or gap. |
| 32 | reminders resume kaise karun? | "Aaj ke follow-ups Rest for today se pause hain. Resume ke liye 'resume' bol dijiye." | Incorrect state claim ("pause hain") — the plan already went out; not paused. |
| 35 | negative or below ₹1,000 balance → follow up? | "Your list has no negative balance or below ₹1,000: Om Agencies ₹1,232…" | Answers current list only; omits the **rule** (probe: follows up ₹1,000+, negatives excluded). |

### PASS highlights

- Exact numbers and arithmetic: q1–q4, q6–q10 (top-2 ₹1,79,280 = 99.32% of ₹1,80,512), q14, q40.
- Hinglish + Devanagari handled; Devanagari answers use Devanagari customer names.
- Ambiguous "Traders" (q5) resolved to both parties, **better than the ASK_BACK label**.
- Confirmations work: q36 "Reminders ki language hindi kar du? [Haan] [Nahi]"; q31 points to **Rest for today**.
- Rules/schedule q26–q30; reply window 10 am–9:30 pm daily, follow-ups Mon–Sat 10 am–6 pm.

## Cross-cutting defects / observations

1. **Followed-up counter is inconsistent with the list view** (q16/q17/q20 = 1 vs
   q11/q12/q18/q39/q40 = 2). Also makes the 25/day remaining count suspect (24 vs 23).
2. **q24 self-contradiction** on excluded debtors ("None" + "Om was not excluded; it wasn't on
   the plan") vs correct q21/q23 wording.
3. **q25 hedges** where q21/q23 answer cleanly — same intent different outcome (non-deterministic
   depth).
4. **q32 wrong state claim** ("follow-ups Rest for today se pause hain") — should say plan already
   ran today / nothing pending.
5. **Daily limit wording**: q27 says no daily limit set, q20 cites the 25/day cap. Distinguish
   configured custom cap vs built-in 25/day limit.
6. **q4 caveat**: "I don't have a live Tally connection; these are the dues from your list." Data is
   right but the wording contradicts the live-Tally setup.
7. **q35 rule vs snapshot**: answered with the current list rather than the ₹1,000+ rule (probe
   earlier did state the rule — non-deterministic).
8. **q38**: passed in this run; the earlier discovery probe with the same intent mis-answered with
   a "Today so far" summary — non-deterministic path.
9. **Live state drift**: probes at 12:10 said followed up = Krishna + Tarun and Om still due; later
   calls reported 1 heard / "Abhi due: Koi nahi". Timestamps + snapshot tag are in every row; a
   future run needs a fresh snapshot.
10. **ASK_BACK labels (4)**: q36 matched a literal confirmation; q5/q31/q32 answered directly
    (acceptable alternative, not a failure) — labels recorded but graded leniently.

## Gaps (not testable on this surface — see plan)

Multi-turn state (rule propose → yes, plan approval, day rollover), cards/button taps, sends /
gating / timing, tool calls / traces, owner_chat LangGraph graph path. `owner-message` sends real
WhatsApp — never used here. No REFUSE-class query in v1 (dataset had none).

## Recommended follow-ups

1. Give agent owners the two concrete defects first: followed-up count inconsistency (q16/17/20)
   and q24 contradiction; plus q32 paused-state wording and q35/q25 depth.
2. Re-snapshot and rerun `scripts/test_ask_pipeline.py --account kiran-hirafoods` → v2 after fixes
   (same 40 rows makes v1→v2 diff clean).
3. Optional: add routing rows (unprefixed → expect ZöChief/ANY) and a small REFUSE class in v2.
