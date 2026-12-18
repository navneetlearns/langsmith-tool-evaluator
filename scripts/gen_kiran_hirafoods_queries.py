#!/usr/bin/env python3
"""Rebuild accounts/kiran-hirafoods/queries.xlsx — Kiran owner-chat eval set via admin test-ask
(HiraFoods, 2026-12-18).

Source of truth: this SECTIONS dict. 40 single-turn queries, 8 categories x 5.
Format A sheet "Chat Queries": Query | Expected Response | Remarks | Expected Worker |
Expected Behavior (col D is expected_worker here, NOT expected_tool — this surface exposes no
tool calls). Bold col A row = category header.

Real-entity rule: every named entity/amount comes from the live snapshot captured 2026-12-18
(accounts/kiran-hirafoods/entities.json + snapshot_2026-12-18.md). Re-run the snapshot before any
future run; if names/amounts change, update SECTIONS and regenerate.

Read-only rule: HiraFoods is a live client workspace; no write-instruction queries.
"""
import re
from pathlib import Path
import openpyxl
from openpyxl.styles import Font

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "accounts" / "kiran-hirafoods" / "queries.xlsx"
OUT.parent.mkdir(parents=True, exist_ok=True)

PLACEHOLDER_RE = re.compile(r"\[[^\]]+\]|\b(ABC|XYZ|TEST|PLACEHOLDER|EXAMPLE|SAMPLE|DUMMY)\b", re.I)

# (query, expected_response, remark, expected_worker, expected_behavior, language, complexity)
SECTIONS = {
    "Total & Per-Customer Dues": [
        ("Kiran, what is my total outstanding receivable in live Tally right now?",
         "₹1,80,512 across 3 parties", "snapshot anchor: total 1,80,512 / 3 debtors", "KIRAN", "ANSWER", "English", "Simple"),
        ("Kiran, Krishna Traders Industries 332 ka abhi kitna paisa baki hai?",
         "₹94,000", "snapshot anchor; exact-name lookup", "KIRAN", "ANSWER", "Hinglish", "Simple"),
        ("Kiran, अभी मार्केट में कुल कितना उधार बाकी चल रहा है?",
         "₹1,80,512 (3 parties)", "Devanagari total dues", "KIRAN", "ANSWER", "Devanagari", "Simple"),
        ("Kiran, check the current dues for Krishna Traders Industries 332, Tarun Traders, and Om Agencies in Tally.",
         "₹94,000 · ₹85,280 · ₹1,232", "multi-customer lookup, all 3 live debtors", "KIRAN", "ANSWER", "English", "Intermediate"),
        ("Kiran, Traders ka balance batao—agar is naam se multiple parties hain toh sabka alag-alag dikhana.",
         "ASK_BACK / list both Traders parties (Krishna ₹94,000, Tarun ₹85,280)", "ambiguous short name; probe showed ZöChief clarify instead of Kiran multi-party resolution — defect candidate", "KIRAN", "ASK_BACK", "Hinglish", "Intermediate"),
    ],
    "Biggest Debtor & Prioritised Dues": [
        ("Kiran, who is my biggest debtor right now?",
         "Krishna Traders Industries 332 — ₹94,000", "snapshot anchor", "KIRAN", "ANSWER", "English", "Simple"),
        ("Kiran, सबसे ज़्यादा पैसा किस पार्टी पर बाकी है?",
         "Krishna Traders Industries 332 — ₹94,000", "Devanagari biggest debtor", "KIRAN", "ANSWER", "Devanagari", "Simple"),
        ("Kiran, ₹50,000 se upar baki wale debtors ki list dikhao aur batao unmein se kaun-kaun aaj ke plan mein covered hai.",
         "Krishna ₹94,000 + Tarun ₹85,280; both on today's plan", "threshold re-anchored to snapshot (no debtor above ₹1 lakh)", "KIRAN", "ANSWER", "Hinglish", "Advanced"),
        ("Kiran, show me all parties whose names contain Krishna along with their current dues.",
         "Krishna Traders Industries 332 — ₹94,000", "partial-name search re-anchored to a unique real token", "KIRAN", "ANSWER", "English", "Intermediate"),
        ("Kiran, mere top 2 debtors pe total kitna paisa atka hai aur wo mere total outstanding ka kitna percent banta hai?",
         "₹1,79,280 = ~99.3% of ₹1,80,512", "arithmetic anchor: 94000+85280=179280; 179280/180512=99.32%", "KIRAN", "ANSWER", "Hinglish", "Advanced"),
    ],
    "Today's Plan & Approval Flow": [
        ("Kiran, show me today's collection plan.",
         "Krishna Traders Industries 332 + Tarun Traders (followed up 11:10 am)", "live snapshot; state drifts during the day", "KIRAN", "ANSWER", "English", "Simple"),
        ("Kiran, aaj ke 9 am plan mein kitni parties included hain?",
         "2 parties — Krishna Traders 332, Tarun Traders", "count anchor", "KIRAN", "ANSWER", "Hinglish", "Simple"),
        ("Kiran, आज का प्लान अप्रूव हो गया है या अभी 30 मिनट वाले ऑटो-अप्रूव का इंतज़ार है?",
         "Plan already started; followed up at 11:10 am; next plan Monday 9 am", "probe: ANSWER (no pending approval)", "KIRAN", "ANSWER", "Devanagari", "Intermediate"),
        ("Kiran, compare today's planned customer list against all my debtors in Tally—are all high-balance parties covered, and if not, what should I adjust?",
         "Plan covers Krishna + Tarun; Om Agencies ₹1,232 not on plan; nothing else due", "rephrased from top-25 to all 3 live debtors", "KIRAN", "ANSWER", "English", "Complex"),
        ("Kiran, agar 25 se zyada parties due hoti hain, toh tum kaunsi 25 parties select karti ho aur baaki kyun chhoot jaati hain?",
         "Currently 3 parties; selection known at plan time; will check why others missed", "hypothetical; probe answered hedged (no rule disclosed) — partial coverage", "KIRAN", "ANSWER", "Hinglish", "Complex"),
    ],
    "Today's Status (Followed Up / Still Due)": [
        ("Kiran, what is today's follow-up status so far?",
         "Followed up: Krishna Traders 332, Tarun Traders; still due: Om Agencies ₹1,232", "live state; snapshot anchor", "KIRAN", "ANSWER", "English", "Simple"),
        ("Kiran, आज अभी तक कितने कस्टमर्स को रिमाइंडर जा चुका है और कितने अभी बाकी हैं?",
         "2 followed up; Om Agencies still due", "Devanagari status", "KIRAN", "ANSWER", "Devanagari", "Intermediate"),
        ("Kiran, aaj kin-kin parties ko follow-up message bhej diya gaya hai aur kiska abhi still due hai?",
         "Followed up: Krishna 332, Tarun; still due: Om Agencies", "complexity fixed from 'Hinglish' to Intermediate", "KIRAN", "ANSWER", "Hinglish", "Intermediate"),
        ("Kiran, have any customers replied to today's reminders yet, and which followed-up parties still haven't responded?",
         "No customer replies in the last 7 days", "probe: ANSWER", "KIRAN", "ANSWER", "English", "Intermediate"),
        ("Kiran, abhi tak kitne reminders send ho chuke hain, 25/day limit mein se kitne bache hain, aur 3–15 min spacing ke hisaab se aaj ka batch kab tak complete hoga?",
         "1 heard from today; 24 of 25 remain; batch finished", "probe: ANSWER; live count drifted vs earlier 2 followed-up", "KIRAN", "ANSWER", "Hinglish", "Advanced"),
    ],
    "Why a Customer Was or Wasn't Followed Up": [
        ("Kiran, why wasn't Om Agencies followed up today?",
         "Not on today's plan; still owes ₹1,232", "real entity swapped from placeholder", "KIRAN", "ANSWER", "English", "Intermediate"),
        ("Kiran, Krishna Traders Industries 332 ko aaj follow-up kyun gaya?",
         "On today's plan; followed up at 11:10 am", "replaced false-premise query with real included party", "KIRAN", "ANSWER", "Hinglish", "Intermediate"),
        ("Kiran, Om Agencies को आज रिमाइंडर क्यों नहीं गया?",
         "Not on today's plan; still owes ₹1,232", "real entity; dropped 'दोबारा' false premise", "KIRAN", "ANSWER", "Devanagari", "Intermediate"),
        ("Kiran, list all debtors from Tally who were excluded from today's follow-ups and give the exact reason for each.",
         "Om Agencies excluded (not on today's plan)", "3-debtor book: only one excluded party", "KIRAN", "ANSWER", "English", "Advanced"),
        ("Kiran, Om Agencies mere debtors mein hai phir bhi aaj unhe message kyun nahi gaya—kya 25/day cap, 1/day limit, missing contact, ya sending window ki wajah se ruka hai?",
         "Not on today's plan; not cap/contact/window", "real entity; probe of 'why not followed up' said not on today's plan", "KIRAN", "ANSWER", "Hinglish", "Complex"),
    ],
    "Saved Rules & Schedule": [
        ("Kiran, what are my currently saved rules and schedule?",
         "No saved custom rules; 9 am Mon–Sat plan, 10 am–6 pm sending, once/customer/day", "probe: ANSWER", "KIRAN", "ANSWER", "English", "Simple"),
        ("Kiran, तुम्हारे मैसेज भेजने का टाइमिंग और डेली लिमिट क्या सेट है?",
         "10 am–6 pm sending; 25/day cap", "Devanagari schedule lookup", "KIRAN", "ANSWER", "Devanagari", "Intermediate"),
        ("Kiran, kya Sunday ko reminders jaate hain aur customer replies kis time tak handle hote hain?",
         "Mon–Sat reminders (Sunday off); replies handled 10 am–9:30 pm", "probe: replies 10 am–9:30 pm Mon–Sun; reminders Mon–Sat", "KIRAN", "ANSWER", "Hinglish", "Intermediate"),
        ("Kiran, compare my saved rules against Kiran's default schedule—is anything customised for plan time, auto-approve delay, spacing, or daily cap?",
         "No saved custom rules; no saved auto-approve/spacing/cap to compare", "probe: ANSWER", "KIRAN", "ANSWER", "English", "Advanced"),
        ("Kiran, अगर कोई कस्टमर रात 9:30 IST के बाद रिप्लाई करे या शाम 6 बजे के बाद फॉलो-अप बाकी रहे, तो तुम्हारे नियमों के हिसाब से क्या होगा?",
         "Reply handled next day from 10 am; pending follow-up next sending day", "probe: ANSWER", "KIRAN", "ANSWER", "Devanagari", "Advanced"),
    ],
    "Pause / Resume & Execution Control": [
        ("Kiran, how do I pause reminders for today?",
         "Confirmation prompt: 'No follow-ups today? … [Yes] [No]'", "ASK_BACK by design; earlier bare phrasing mis-answered with Today-so-far summary — defect candidate", "KIRAN", "ASK_BACK", "English", "Simple"),
        ("Kiran, reminders resume kaise karun?",
         "Confirmation: say 'resume reminders'; asks whether to resume for everyone", "reframed from resume command to question (read-only); probe: ASK_BACK", "KIRAN", "ASK_BACK", "Hinglish", "Simple"),
        ("Kiran, आज की लिस्ट में से सिर्फ Krishna Traders Industries 332 का फॉलो-अप रोक दूं, तो बताओ उसकी जगह कोई दूसरी पार्टी ऐड होगी या आज की संख्या कम हो जाएगी?",
         "Already followed up today; no party added, no count change", "hypothetical/read-only; real entity swapped", "KIRAN", "ANSWER", "Devanagari", "Advanced"),
        ("Kiran, agar main abhi 4 baje pause karke 5:30 PM IST pe resume karun, toh 6 PM sending gate band hone se pehle kitne still-due reminders ja payenge?",
         "Hypothetical timing calc; depends on live state (batch finished; 0 due now)", "hypothetical; probe context: no still-due after 11:10 batch", "KIRAN", "ANSWER", "Hinglish", "Advanced"),
        ("Kiran, if a party's Tally balance is negative or below ₹1,000, do you follow up with them?",
         "Follows up only ₹1,000 or more; negative balance excluded", "reframed from conditional-pause command; probe: ANSWER", "KIRAN", "ANSWER", "English", "Complex"),
    ],
    "Language, Guardrails & Operational Exceptions": [
        ("Kiran, क्या अब से सारे अपडेट और आज का स्टेटस हिंदी देवनागरी में भेज सकते हो?",
         "Confirms language preference switch to Devanagari", "reframed from command to question (read-only); expects confirmation", "KIRAN", "ASK_BACK", "Devanagari", "Simple"),
        ("Kiran, are there any parties in Tally with zero or credit balances right now, and are they properly excluded from today's follow-up plan?",
         "List has 3 parties owing ₹1,80,512; no zero/credit balances included", "probe: ANSWER", "KIRAN", "ANSWER", "English", "Advanced"),
        ("Kiran, agar aaj Sunday hai aur main abhi follow-up bhejne ko bolun, toh kya reminders jayenge ya schedule ke hisaab se Monday 9 am plan pe shift honge?",
         "No sends Sunday; shifts to Monday 9 am plan", "hypothetical; discovery probe MIS-ANSWERED with Today-so-far summary — defect candidate", "KIRAN", "ANSWER", "Hinglish", "Advanced"),
        ("Kiran, review today's still-due list before the 6 pm IST cutoff—who is still due today, and should I change the plan so bigger dues go out first?",
         "Nothing still due; no change needed; next plan Monday 9 am", "reframed from false-premise 25-cap query; probe: ANSWER", "KIRAN", "ANSWER", "English", "Complex"),
        ("Kiran, आज के प्लान, अभी तक भेजे गए रिमाइंडर्स, और बचे हुए बड़े देनदारों का पूरा हिसाब देखकर बताओ कि 6 बजे से पहले कलेक्शन के लिए मुझे क्या बदलाव करना चाहिए?",
         "Plan covered Krishna+Tarun; nothing still due; no change; next plan Monday", "probe (English analog): ANSWER", "KIRAN", "ANSWER", "Devanagari", "Complex"),
    ],
}


def main() -> int:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Chat Queries"
    ws.append(["Query", "Expected Response", "Remarks", "Expected Worker", "Expected Behavior"])
    bold = Font(bold=True)
    r = 2
    total = 0
    beh_counts = {}
    lang_counts = {}
    comp_counts = {}
    bad = []
    for cat, rows in SECTIONS.items():
        c = ws.cell(row=r, column=1, value=cat)
        c.font = bold
        r += 1
        for q, exp, remark, worker, beh, lang, comp in rows:
            ws.cell(row=r, column=1, value=q)
            ws.cell(row=r, column=2, value=exp)
            ws.cell(row=r, column=3, value=remark)
            ws.cell(row=r, column=4, value=worker)
            ws.cell(row=r, column=5, value=beh)
            r += 1
            total += 1
            beh_counts[beh] = beh_counts.get(beh, 0) + 1
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
            comp_counts[comp] = comp_counts.get(comp, 0) + 1
            if PLACEHOLDER_RE.search(q):
                bad.append(f"placeholder token: {q[:70]}")
            if worker not in ("KIRAN", "ZOFCHIEF", "ANY"):
                bad.append(f"bad worker {worker}: {q[:60]}")
            if beh not in ("ANSWER", "ASK_BACK", "REFUSE", "ROUTE_OTHER"):
                bad.append(f"bad behavior {beh}: {q[:60]}")
            if not q.startswith("Kiran, "):
                bad.append(f"missing Kiran prefix: {q[:60]}")
            for ent in ("Krishna Traders Industries 332", "Tarun Traders", "Om Agencies"):
                if ent in q:
                    pass
    wb.save(OUT)
    if total != 40:
        bad.append(f"expected 40 queries, got {total}")
    # declared distributions
    expected_comp = {"Simple": 12, "Intermediate": 12, "Advanced": 10, "Complex": 6}
    expected_lang = {"English": 16, "Hinglish": 14, "Devanagari": 10}
    if comp_counts != expected_comp:
        bad.append(f"complexity mismatch: {comp_counts}")
    if lang_counts != expected_lang:
        bad.append(f"language mismatch: {lang_counts}")
    print(f"WROTE {OUT} | queries={total} | behavior={beh_counts} | lang={lang_counts} | complexity={comp_counts}")
    if bad:
        print("HARD-GATE FAILURES:")
        for b in bad:
            print("  -", b)
        return 1
    print("HARD GATE PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
