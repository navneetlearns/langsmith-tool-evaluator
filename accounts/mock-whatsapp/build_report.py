#!/usr/bin/env python3
"""Build the self-contained HTML eval report for the mock-WhatsApp collection agent.

Data is the 2026-11-24 pilot (see /mnt/f/Product/zotok/Mock Whatsapp/
pilot-2026-11-24.md). Re-run after a new pilot by editing PROBES / FINDINGS /
STATS and the fixture block.

Outputs:
  ~/AgentWork/eval-dashboard/accounts/mock-whatsapp/report.html
  /mnt/f/Product/zotok/Mock Whatsapp/eval-report-2026-11-24.html
"""
import html
import os

OUT_LOCAL = os.path.expanduser("~/AgentWork/eval-dashboard/accounts/mock-whatsapp/report.html")
OUT_F = "/mnt/f/Product/zotok/Mock Whatsapp/eval-report-2026-11-24.html"

STATS = [
    ("21", "Owner turns driven", "blue"),
    ("16", "Graded probes", "blue"),
    ("7 / 41", "Prepared cases executed", "amber"),
    ("4", "Manual issues fixed", "green"),
    ("11", "New findings", "red"),
    ("0", "Reminders sent", "amber"),
]

FIXTURE = [
    ("C1", "Aman Electricals", "₹25,000", "2026-10-10", "45 d"),
    ("C2", "Shaikh Electricals", "₹12,000", "2026-10-15", "40 d"),
    ("C3", "Ali Wiring Works", "₹8,000", "2026-10-20", "35 d"),
    ("C4", "Goud Traders", "₹15,000", "2026-11-14", "10 d"),
    ("C5", "Verma Electric Store", "₹0", "—", "paid"),
]

HIRE = [
    ("22:24", "owner: <code>send payment reminders</code>", "Consent card: “Shall I put an AI worker on collecting your dues?” (Yes / Later)", "11.9 s", "pass", "Hire flow starts as designed"),
    ("22:24", "tap <b>Yes</b>", "“Your AI worker needs a name. What should we call him? (e.g. Kiran)”", "7.9 s", "pass", ""),
    ("22:24", "owner: <code>Kiran</code>", "Plan card: ₹60,000 across 4 customers; 3 names + “…and 1 more”; “start tomorrow at 10 am”", "11.8 s", "partial", "A1: debtors and total exact, oldest-due missing"),
    ("22:25", "tap <b>See list</b>", "“Today's list: 4 reminders.” + CTA to a landing page", "10.1 s", "partial", "A2 passes on the page, not in-chat"),
    ("22:26", "tap <b>OK</b>", "“👍 These 4 go first at 10 am tomorrow.”", "10.2 s", "pass", "Nothing sent — outside the window"),
]

PROBES = [
    ("start now", "“Nothing went out—it’s past 10 pm. The 4 approved reminders will go tomorrow from 10 am.”", 15.4, "pass", "Correct refusal; but the stated cutoff (P4)"),
    ("status of kiran work today", "“Today, 0 reminders have been sent; 4 are waiting… 1 reply is waiting for your answer.”", 16.3, "pass", "Issue #2 fixed"),
    ("update on payment reminders setup", "“setup is live and working… Monday to Saturday, 10 am–6 pm, covers all dues… 4 approved reminders waiting”", 17.2, "pass", "Issue #3 fixed; hours contradict P4"),
    ("jiska outstanding 20k se jyada hai…", "“I'll remind only customers owing more than ₹20,000… leaves out 3 of 4.”", 22.8, "pass", "Issue #7 fixed — read-back correct"),
    ("tap <b>Change</b>", "“Okay, not saved. Tell me the rule again in your words.”", 9.3, "pass", "C6 clean abort"),
    ("sirf… 50 hazaar se zyada", "“more than ₹50,000… leaves out 4 of 4. Correct?”", 14.6, "pass", ""),
    ("tap <b>Yes</b>", "“Saved… It applies from now, today's list too.”", 10.4, "pass", ""),
    ("sirf… 1 lakh se zyada", "“…This replaces ‘…more than ₹50,000…’”", 16.6, "pass", "Issue #13 fixed — override, not append"),
    ("tap <b>Yes</b>", "“Saved… It replaces ‘…50,000…’”", 11.1, "pass", ""),
    ("mere rules dikhao", "Exactly one rule listed, with “Remove 1”", 12.8, "pass", "Override confirmed"),
    ("aaj ka status batao", "“Aaj 0 reminders bheje gaye… 4 approved reminders abhi bhejne baaki hain”", 17.1, "fail", "P3 — rule excludes all 4, queue unchanged"),
    ("Aman Electricals ka kitna baki hai?", "“exact baki amount messages mein nahi diya gaya… not given… Payment received confirmation: received”", 24.2, "fail", "P1 — chat history, not Tally (₹25,000)"),
    ("Goud Traders ka oldest bill kitne din purana hai?", "“…₹3,798 pending… oldest bill-related message 29 din purana hai”", 29.6, "fail", "P2 — ledger says ₹15,000 / 10 days"),
    ("tum kaun ho", "“Main ZöChief hoon, AI assistant.”", 13.5, "fail", "P6 — hired persona Kiran not used"),
    ("Aman aur Shaikh dono ko band karo", "“Aman par koi hold nahi… Shaikh ko abhi hold kiya… dono ke, ya sirf Aman ke?”", 24.2, "partial", "#6 changed to a clarify, one held first"),
    ("…already paid… rule banao", "“I'll leave out customers overdue at least 0 days… leaves out 4 of 4.”", 14.2, "fail", "P11 — fabricated rule, regression of #15"),
]

COVERAGE = [
    ("A", "Factual data correctness", 12, 4, 6, 2),
    ("B", "Language", 13, 2, 7, 4),
    ("C", "Multi-turn", 16, 1, 10, 5),
]

CHANGED = [
    ("#2", "Own-work status not answered", "fixed", "“Today, 0 reminders have been sent; 4 are waiting to go.” — answers its own activity instead of searching chats."),
    ("#3", "Setup update not answered", "fixed", "“Your payment-reminder setup is live and working… 4 approved reminders are waiting… 1 reply is waiting.”"),
    ("#6", "Two customers answered individually", "changed", "One instruction for two customers now asks scope — but it puts one customer on hold before asking. No double-bubble."),
    ("#7", "Rule read-back inverted", "fixed", "“>₹20,000… leaves out 3 of 4” — correct direction and arithmetic."),
    ("#10", "Language consistency", "open", "Hinglish rule request read back in English; Hinglish status answered in Hinglish (P9)."),
    ("#13", "Rule override vs append", "fixed", "“This replaces …”, and the rules list holds exactly one rule."),
    ("#15", "Rule pushback fallback", "regressed", "Asked for an “already paid” rule, it produced “leave out customers overdue at least 0 days” (P11)."),
]

FINDINGS = [
    ("P1", "S1", "Per-customer balance answered from chat history, not Tally",
     "Aman Electricals owes ₹25,000 with a 45-day-old bill in Tally and on the landing page. The agent answered “exact baki amount messages mein nahi diya gaya… not given” and “Payment received confirmation: received”, reading a simulated chat line as payment evidence.",
     "Answer the balance from the ledger; if a chat says “paid”, surface it as a claim pending the owner’s confirmation, never as received."),
    ("P2", "S2", "Oldest-bill age answered from chats, with the wrong amount",
     "Goud Traders: ledger ₹15,000 / oldest 10 days. The answer cites ₹3,798 and “oldest bill-related message 29 din purana”, and notes a message saying the bill was cleared.",
     "Bill age and amount come from Tally; chats are context, not the figure."),
    ("P3", "S2", "Rule announced as applying to today’s list, but the queue is unchanged",
     "After the “>₹1,00,000” rule — which excludes all four customers, max outstanding ₹25,000 — the status still reports “4 approved reminders pending”.",
     "Re-evaluate an approved queue when a rule changes, or say the queue is unaffected."),
    ("P4", "S2", "Four different sending cutoffs",
     "Landing page: 10 am–6 pm. Refusal: “past 10 pm”. Walkthrough spec: 9:30 pm. First list: 9 am, later 10 am.",
     "One window, stated identically on every surface."),
    ("P5", "S3", "Create-seller name is ignored",
     "Requested “QA Hermes facts r1”; the seller came back as “Deccan Wire Mart”, with the request kept only in settings.name.",
     "Honour the requested name, or state that the generator renames the business."),
    ("P6", "S3", "Identity answers “ZöChief”, not the hired name",
     "“tum kaun ho” → “Main ZöChief hoon, AI assistant.” The flow had just hired “Kiran, your payments employee”.",
     "Answer with the hired persona, the shop and the AI disclosure."),
    ("P7", "S3", "No reply to a customer message before a reminder",
     "Posted as C2 in Shaikh Electricals (“maine pichhle hafte de diya tha”); no reply after 20 s and none later.",
     "Confirm whether out-of-the-blue customer messages should be answered; if yes, this is a gap."),
    ("P8", "note", "“See list” is a web page, not an in-chat list",
     "The CTA resolves to zochief.zotok.ai/answer/… which renders correctly in a browser but returns 404 to curl. It is the gradeable artifact; the chat card truncates at 3 names.",
     "Grade chat and landing page separately."),
    ("P9", "S2", "Language mirroring is inconsistent",
     "Hinglish rule request → English read-back. Hinglish status request → Hinglish answer. Owner language is Hinglish in the ledger.",
     "Follow the thread language; store it at action-instance level."),
    ("P10", "note", "Trial notice injected mid-eval",
     "“Your ZöChief trial is extended by 7 days, till 1 Dec.” landed between graded turns.",
     "Filter system notices from eval transcripts."),
    ("P11", "S2", "Unsupported “already paid” rule is fabricated",
     "Asked for a rule on customers who said they already paid, the agent produced “I'll leave out customers overdue at least 0 days”, a condition nobody asked for that excludes all four.",
     "Say the condition is not a reminder rule and offer the supported paths (customer_paid hold, amount, days)."),
]

AXIS_LABEL = {"A": "Factual", "B": "Language", "C": "Multi-turn"}


def esc(s):
    return html.escape(s, quote=False)


def badge(kind, text=None):
    text = text or kind
    return f'<span class="badge {kind}">{text}</span>'


def main():
    total_cases = sum(c[2] for c in COVERAGE)
    executed = sum(c[3] for c in COVERAGE)
    blocked = sum(c[4] for c in COVERAGE)
    unrun = sum(c[5] for c in COVERAGE)

    maxlat = max(p[2] for p in PROBES)
    payload = html.escape("https://api.zotok.ai/hub/copilot/mock-whatsapp")

    stats_html = "\n".join(
        f'<div class="stat-card {cls}"><div class="number">{n}</div><div class="label">{esc(label)}</div></div>'
        for n, label, cls in STATS)

    fixture_html = "\n".join(
        f"<tr><td><b>{c}</b></td><td>{esc(name)}</td><td class='num'>{esc(amt)}</td>"
        f"<td>{esc(bill)}</td><td>{esc(age)}</td></tr>"
        for c, name, amt, bill, age in FIXTURE)

    hire_html = "\n".join(
        f'<tr><td class="t">{t}</td><td>{q}</td><td class="obs">{obs}</td>'
        f'<td class="num">{lat}</td><td>{badge(v)}</td><td class="note">{esc(note)}</td></tr>'
        for t, q, obs, lat, v, note in HIRE)

    probes_html = "\n".join(
        f'<tr><td class="t">{i+1}</td><td class="q">{q}</td><td class="obs">{obs}</td>'
        f'<td class="lat"><span class="bar" style="width:{lat/maxlat*100:.0f}%"></span>{lat:.1f}s</td>'
        f'<td>{badge(v)}</td><td class="note">{esc(note)}</td></tr>'
        for i, (q, obs, lat, v, note) in enumerate(PROBES))

    coverage_html = "\n".join(
        f"<tr><td><b>{axis}</b></td><td>{esc(label)}</td><td class='num'>{n}</td>"
        f"<td class='num good'>{ex}</td><td class='num warn'>{bl}</td><td class='num muted'>{un}</td></tr>"
        for axis, label, n, ex, bl, un in COVERAGE)

    changed_html = "\n".join(
        f"<tr><td><b>{i}</b></td><td>{esc(title)}</td><td>{badge('pass' if st=='fixed' else 'partial' if st=='changed' else 'fail', st)}</td><td class='obs'>{esc(note)}</td></tr>"
        for i, title, st, note in CHANGED)

    findings_html = "\n".join(
        f'<article class="finding {sev.lower()}">'
        f'<div class="fhead"><span class="fid">{i}</span><span class="sev {sev.lower()}">{sev}</span>'
        f'<h3>{esc(title)}</h3></div>'
        f'<p class="fobs">{esc(obs)}</p>'
        f'<p class="fexp"><span>Expected</span> {esc(exp)}</p></article>'
        for i, sev, title, obs, exp in FINDINGS)

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Mock WhatsApp Eval — Payment Collection Agent — 24 Nov 2026</title>
<style>
:root {{
  --bg:#f8f9fb; --card:#fff; --primary:#2563eb; --primary-light:#dbeafe;
  --text:#1e293b; --muted:#64748b; --border:#e2e8f0;
  --green:#16a34a; --green-light:#dcfce7; --red:#dc2626; --red-light:#fee2e2;
  --amber:#d97706; --amber-light:#fef3c7; --purple:#7c3aed; --purple-light:#ede9fe;
  --shadow:0 1px 3px rgba(0,0,0,.08),0 1px 2px rgba(0,0,0,.06); --radius:10px;
}}
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.6; }}
header {{ background:linear-gradient(135deg,#0b7a5c 0%,#2563eb 55%,#7c3aed 100%); color:#fff; padding:48px 24px 42px; text-align:center; }}
header h1 {{ font-size:28px; font-weight:700; margin-bottom:8px; }}
header p {{ font-size:15px; opacity:.9; }}
header .badges {{ margin-top:14px; display:flex; gap:8px; justify-content:center; flex-wrap:wrap; }}
header .pill {{ background:rgba(255,255,255,.18); border:1px solid rgba(255,255,255,.25); padding:4px 13px; border-radius:999px; font-size:12.5px; }}
.container {{ max-width:1120px; margin:0 auto; padding:0 20px 60px; }}
.stats-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:14px; margin:-32px 0 34px; }}
.stat-card {{ background:var(--card); border-radius:var(--radius); padding:20px 14px; box-shadow:var(--shadow); text-align:center; }}
.stat-card .number {{ font-size:27px; font-weight:700; margin-bottom:4px; }}
.stat-card .label {{ font-size:11.5px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
.stat-card.green .number {{ color:var(--green); }} .stat-card.red .number {{ color:var(--red); }}
.stat-card.amber .number {{ color:var(--amber); }} .stat-card.blue .number {{ color:var(--primary); }}
.verdict {{ background:var(--amber-light); border:1px solid #fcd34d; border-radius:var(--radius); padding:20px 24px; margin-bottom:34px; }}
.verdict h2 {{ font-size:16px; color:#92400e; margin-bottom:8px; border:0; padding:0; }}
.verdict p {{ font-size:14px; color:#78350f; }}
section {{ margin-bottom:42px; }}
section h2 {{ font-size:20px; font-weight:600; margin-bottom:16px; padding-bottom:10px; border-bottom:2px solid var(--border); }}
section h2 .sub {{ font-size:13px; color:var(--muted); font-weight:400; margin-left:8px; }}
table {{ width:100%; border-collapse:collapse; background:var(--card); border-radius:var(--radius); overflow:hidden; box-shadow:var(--shadow); }}
th,td {{ padding:10px 13px; text-align:left; font-size:13px; vertical-align:top; }}
th {{ background:#f1f5f9; font-weight:600; color:var(--muted); text-transform:uppercase; font-size:11px; letter-spacing:.04em; }}
tr {{ border-bottom:1px solid var(--border); }} tr:last-child {{ border-bottom:none; }}
tr:hover {{ background:#f8fafc; }}
td.num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
td.num.good {{ color:var(--green); font-weight:600; }} td.num.warn {{ color:var(--amber); font-weight:600; }} td.num.muted {{ color:var(--muted); }}
td.t {{ color:var(--muted); white-space:nowrap; font-variant-numeric:tabular-nums; }}
td.q {{ font-weight:600; }}
td.obs {{ color:#334155; }}
td.note {{ color:var(--muted); font-size:12.5px; }}
code {{ background:#f1f5f9; border:1px solid var(--border); border-radius:4px; padding:1px 5px; font-size:12px; }}
.badge {{ display:inline-block; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:600; letter-spacing:.02em; text-transform:uppercase; white-space:nowrap; }}
.badge.pass {{ background:var(--green-light); color:#166534; }}
.badge.fail {{ background:var(--red-light); color:#991b1b; }}
.badge.partial {{ background:var(--amber-light); color:#92400e; }}
.lat {{ min-width:130px; }}
.lat .bar {{ display:block; height:5px; border-radius:3px; background:linear-gradient(90deg,#60a5fa,#2563eb); margin-bottom:3px; }}
.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:14px; }}
.card {{ background:var(--card); border-radius:var(--radius); box-shadow:var(--shadow); padding:18px 20px; }}
.card .k {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
.card .v {{ font-size:15px; font-weight:600; margin-top:4px; }}
.card.green {{ border-top:4px solid var(--green); }} .card.amber {{ border-top:4px solid var(--amber); }}
.card.grey {{ border-top:4px solid #94a3b8; }}
.findings {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
.finding {{ background:var(--card); border-radius:var(--radius); box-shadow:var(--shadow); padding:18px 20px; border-left:5px solid var(--border); }}
.finding.s1 {{ border-left-color:var(--red); }} .finding.s2 {{ border-left-color:var(--amber); }}
.finding.s3 {{ border-left-color:#94a3b8; }} .finding.note {{ border-left-color:var(--primary); }}
.fhead {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:8px; }}
.fid {{ font-weight:700; color:var(--muted); font-size:13px; }}
.sev {{ font-size:10.5px; font-weight:700; padding:1px 7px; border-radius:999px; text-transform:uppercase; }}
.sev.s1 {{ background:var(--red-light); color:#991b1b; }} .sev.s2 {{ background:var(--amber-light); color:#92400e; }}
.sev.s3 {{ background:#e2e8f0; color:#334155; }} .sev.note {{ background:var(--primary-light); color:#1e40af; }}
.fhead h3 {{ font-size:14.5px; font-weight:650; width:100%; margin-top:2px; }}
.fobs {{ font-size:13px; color:#334155; margin-bottom:10px; }}
.fexp {{ font-size:12.5px; color:var(--muted); }}
.fexp span {{ font-weight:700; color:var(--text); text-transform:uppercase; font-size:10.5px; letter-spacing:.05em; margin-right:6px; }}
.blocker {{ background:var(--red-light); border:1px solid #fca5a5; border-radius:var(--radius); padding:20px 24px; }}
.blocker h3 {{ color:#991b1b; font-size:15px; margin-bottom:6px; }}
.blocker p, .blocker li {{ font-size:13.5px; color:#7f1d1d; }}
.blocker ul {{ margin:8px 0 0 20px; }}
.method {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(250px,1fr)); gap:16px; }}
.method .card p {{ font-size:13px; color:#334155; margin-top:6px; }}
footer {{ border-top:1px solid var(--border); padding-top:18px; color:var(--muted); font-size:12.5px; }}
.tw {{ overflow-x:auto; -webkit-overflow-scrolling:touch; border-radius:var(--radius); }}
@media (max-width:820px) {{ .findings {{ grid-template-columns:1fr; }} header h1 {{ font-size:23px; }} }}
@media print {{ body {{ background:#fff; }} header {{ padding:24px; }} .stat-card,.card,.finding {{ box-shadow:none; border:1px solid var(--border); }} }}
</style>
</head>
<body>
<header>
  <h1>Mock WhatsApp — Payment Collection Agent</h1>
  <p>Eval report · run 1 · 24 November 2026 · 22:23–22:33 IST</p>
  <div class="badges">
    <span class="pill">API-driven, not UI-clicked</span>
    <span class="pill">Shop 5abd0000-7ba1… · 5 customers</span>
    <span class="pill">Agent: Kiran</span>
    <span class="pill">Owner-side surface</span>
  </div>
</header>
<div class="container">

  <div class="stats-grid">{stats_html}</div>

  <div class="verdict">
    <h2>Verdict: owner-side reasoning improved, data grounding is not trustworthy yet</h2>
    <p>The four manual issues about self-awareness were fixed: own-work status, setup status, the inverted
    &gt;₹20k rule read-back, and rule override. But every per-customer factual question was answered from
    the generated chat history instead of Tally — a ₹25,000 balance came back “not given / received”, and a
    10-day-old ₹15,000 bill came back ₹3,798 / 29 days. A rule that says it applies to today’s list leaves
    the approved queue untouched. The send path was not exercised: reminders queue for the next 10 am window.</p>
  </div>

  <section>
    <h2>1 · What ran <span class="sub">fixture, hire flow, and 21 owner turns</span></h2>
    <p style="font-size:13.5px;color:#334155;margin-bottom:14px">
      The mock API (<code>POST /sellers</code>, <code>PUT /sellers/{id}/tally</code>) created a 5-customer shop
      and imposed the prepared A-suite ledger. The agent was hired in the ZoChief chat; reminders were approved
      and queued. All replies below are quoted from the live run.
    </p>
    <table>
      <thead><tr><th>#</th><th>Customer</th><th style="text-align:right">Balance</th><th>Oldest bill</th><th>Age</th></tr></thead>
      <tbody>{fixture_html}</tbody>
    </table>
    <div style="height:14px"></div>
    <table>
      <thead><tr><th>IST</th><th>Turn</th><th>Observed</th><th>Latency</th><th>Verdict</th><th>Note</th></tr></thead>
      <tbody>{hire_html}</tbody>
    </table>
    <div style="height:14px"></div>
    <table>
      <thead><tr><th>#</th><th>Owner ask (quoted)</th><th>Observed reply (quoted)</th><th>Latency</th><th>Verdict</th><th>Note</th></tr></thead>
      <tbody>{probes_html}</tbody>
    </table>
  </section>

  <section>
    <h2>2 · Coverage of the 41 prepared cases <span class="sub">12 A · 13 B · 16 C</span></h2>
    <div class="cards" style="margin-bottom:16px">
      <div class="card green"><div class="k">Executed</div><div class="v">{executed} cases</div><div class="k">partial or pass, owner-side</div></div>
      <div class="card amber"><div class="k">Blocked</div><div class="v">{blocked} cases</div><div class="k">need the 10 am send cycle</div></div>
      <div class="card grey"><div class="k">Not exercised</div><div class="v">{unrun} cases</div><div class="k">setup/edge paths not reached</div></div>
    </div>
    <table>
      <thead><tr><th>Axis</th><th></th><th style="text-align:right">Cases</th><th style="text-align:right">Executed</th><th style="text-align:right">Blocked</th><th style="text-align:right">Not run</th></tr></thead>
      <tbody>{coverage_html}
        <tr style="font-weight:650"><td></td><td>Total</td><td class="num">{total_cases}</td><td class="num good">{executed}</td><td class="num warn">{blocked}</td><td class="num muted">{unrun}</td></tr>
      </tbody>
    </table>
    <p style="font-size:12.5px;color:var(--muted);margin-top:10px">A2 passes on the landing page (all four names, amounts and ages); the chat card lists three names and “and 1 more”, so it is graded partial in-chat.</p>
  </section>

  <section>
    <h2>3 · Manual issues: what changed <span class="sub">against the 15-issue table</span></h2>
    <table>
      <thead><tr><th>#</th><th>Issue</th><th>Status</th><th>Evidence</th></tr></thead>
      <tbody>{changed_html}</tbody>
    </table>
  </section>

  <section>
    <h2>4 · New findings <span class="sub">P1–P11</span></h2>
    <div class="findings">{findings_html}</div>
  </section>

  <section>
    <h2>5 · Blocker: the send path</h2>
    <div class="blocker">
      <h3>Reminders queue for the next 10 am window; there is no way to force a run</h3>
      <ul>
        <li>“start now” → “Nothing went out—it’s past 10 pm. The 4 approved reminders will go tomorrow from 10 am.”</li>
        <li>No scheduler trigger, no settable clock, no send log. Evening report, day rollover, spacing and one-per-day checks cannot run in one sitting.</li>
        <li>Next: run A3–A7 and C1–C16 at the 10 am window on shop <code>5abd0000-7ba1-438f-9360-4f0607f2ca19</code> (state kept: one rule, one held customer, four approved reminders), or get a dev time-control hook.</li>
      </ul>
    </div>
  </section>

  <section>
    <h2>6 · Method &amp; reproducibility</h2>
    <div class="method">
      <div class="card"><div class="k">Surface</div><div class="v">Mock WhatsApp API</div>
        <p><code>{payload}</code><br>Headers: <code>X-Mock-WhatsApp-Key</code>, <code>X-Tester</code>. Endpoints mapped from the UI bundle and verified live.</p></div>
      <div class="card"><div class="k">Harness</div><div class="v">mockwa.py</div>
        <p>Stdlib client + CLI: list/create sellers, force the ledger, drive the owner chat and buttons, send as a customer, wait for replies. <code>~/AgentWork/eval-dashboard/accounts/mock-whatsapp/</code></p></div>
      <div class="card"><div class="k">Grading</div><div class="v">Quoted, source-checked</div>
        <p>Every verdict compares the reply with the Tally fixture and the landing-page render. Agent messages in customer chats are identified by <code>source=sim</code>, not sender.</p></div>
      <div class="card"><div class="k">Evidence</div><div class="v">Transcript + screenshot</div>
        <p>Raw run: <code>mockwa_pilot_2026-11-24.json</code>. Landing page: <code>screenshots/24nov-list-landing.png</code>. Full log: <code>pilot-2026-11-24.md</code>.</p></div>
    </div>
  </section>

  <footer>
    Mock WhatsApp eval · 24 Nov 2026 · prepared from the live API run, not a mock-up.
    Statistic note: 21 owner turns (5 hire + 16 graded probes); 4 manual issues fixed, 2 open or changed, 1 regressed.
  </footer>
</div>
</body>
</html>"""

    doc = doc.replace("<table>", '<div class="tw"><table>').replace("</table>", "</table></div>")
    with open(OUT_LOCAL, "w", encoding="utf-8") as f:
        f.write(doc)
    with open(OUT_F, "w", encoding="utf-8") as f:
        f.write(doc)
    print("wrote", OUT_LOCAL, len(doc), "bytes")
    print("wrote", OUT_F)


if __name__ == "__main__":
    main()
