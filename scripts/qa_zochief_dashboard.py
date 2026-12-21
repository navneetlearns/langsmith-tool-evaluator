#!/usr/bin/env python3
"""QA the rendered ZöChief test-account dashboard: real Chromium render + assertions against
accounts/zochief-test/runs/query_results_v2.jsonl and grades_v2.json.

Writes qa/zochief-test.png and qa/zochief-test-raw.png for human inspection.
Usage: python3 scripts/qa_zochief_dashboard.py [port]
"""
import io
import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "langsmith-tool-evaluator/docs"
RUNS = ROOT / "accounts/zochief-test/runs"
RUN_FILE = RUNS / "query_results_v2.jsonl"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8892
URL = f"http://127.0.0.1:{PORT}/zochief-test/index.html"

rows = [json.loads(l) for l in RUN_FILE.read_text().splitlines() if l.strip()]
grades = json.loads((RUNS / "grades_v2.json").read_text())["verdicts"]
N = len(rows)
conv_ids = [r["conversation_id"] for r in rows]
expected_counts = {"PASS": 0, "PARTIAL": 0, "FAIL": 0}
for v in grades.values():
    expected_counts[v[0]] += 1

MUST = ["₹19,47,925.76", "₹7,99,751.03", "₹4,11,219.41", "₹12,10,970.44",
        "Khushboo", "11 PASS · 5 PARTIAL · 14 FAIL"]
runtext = RUN_FILE.read_text() + (RUNS / "grades_v2.json").read_text()

results = {}
server = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                          cwd=str(DOCS), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)


def band_ink(png_bytes, band=120, drop=10.0):
    """Min fraction of non-background pixels over horizontal bands of the page screenshot."""
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    w, h = im.size
    px = im.load()
    bg = px[4, h - 4]
    fracs = []
    for y0 in range(0, h, band):
        ink = tot = 0
        for y in range(y0, min(y0 + band, h), 4):
            for x in range(0, w, 4):
                r, g, b = px[x, y]
                tot += 1
                if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > drop * 3:
                    ink += 1
        fracs.append(ink / tot if tot else 0)
    return min(fracs), sum(fracs) / len(fracs)


def centre_lum(png_bytes):
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    w, h = im.size
    r, g, b = im.getpixel((w // 2, h // 2))
    return round(0.2126 * r + 0.7152 * g + 0.0722 * b, 1)


try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 1000})
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(400)
        r = {"url": URL, "js_errors": errs, "title": page.title()}

        r["tiles"] = page.locator(".grid .tile").count()
        r["tile_numbers"] = [t.strip() for t in page.locator(".tile-n").all_inner_texts()]
        r["explorer_rows"] = page.locator("#tbody tr").count()
        r["scorecard_sum"] = sum(int(x) for x in r["tile_numbers"] if x.isdigit())
        r["doc_scroll_w"] = page.evaluate("document.documentElement.scrollWidth")
        r["viewport_w"] = page.evaluate("window.innerWidth")

        ov = page.locator("#pane-ov").inner_text()
        r["missing_on_overview"] = [m for m in MUST if m not in ov]
        r["figures_not_in_runfile"] = [m for m in MUST if m.startswith("₹") and m not in runtext]

        # filters
        page.select_option("#f-out", "FAIL")
        page.wait_for_timeout(150)
        r["filter_fail_label"] = page.locator("#rc").inner_text()
        r["filter_fail_visible"] = page.locator("#tbody tr:visible").count()
        page.select_option("#f-out", "PASS")
        page.wait_for_timeout(150)
        r["filter_pass_visible"] = page.locator("#tbody tr:visible").count()
        page.select_option("#f-out", "")
        page.select_option("#f-cat", "List intents")
        page.wait_for_timeout(150)
        r["filter_cat_list_label"] = page.locator("#rc").inner_text()
        page.select_option("#f-cat", "")
        page.wait_for_timeout(100)

        # dev tab
        page.click('button[data-tab="dev"]')
        page.wait_for_timeout(250)
        r["dev_pane_visible"] = page.locator("#pane-dev").is_visible()
        r["dev_text_len"] = len(page.locator("#pane-dev").inner_text())
        r["dev_latency_rows"] = page.locator("#pane-dev table.tbl tbody tr").count()

        # raw tab
        page.click('button[data-tab="raw"]')
        page.wait_for_timeout(250)
        r["raw_pane_visible"] = page.locator("#pane-raw").is_visible()
        r["raw_blocks"] = page.locator("details.raw").count()
        r["raw_index_rows"] = page.locator("#pane-raw table.tbl tbody tr").count()
        page_html = page.content()
        r["conv_ids_missing_on_page"] = [c for c in conv_ids if c not in page_html]
        page.locator("details.raw").first.click()
        page.wait_for_timeout(150)
        r["raw_first_input_len"] = len(page.locator("details.raw pre.io").first.inner_text())
        r["raw_first_output_len"] = len(page.locator("details.raw").first.locator(".ans").inner_text())
        page.screenshot(path=str(ROOT / "qa/zochief-test-raw.png"), full_page=False)

        # back to overview for the full-page screenshot
        page.click('button[data-tab="ov"]')
        page.wait_for_timeout(200)
        shot = ROOT / "qa/zochief-test.png"
        shot.parent.mkdir(exist_ok=True)
        page.screenshot(path=str(shot), full_page=True)
        r["screenshot_bytes"] = shot.stat().st_size
        png = shot.read_bytes()
        r["min_band_ink"], r["mean_band_ink"] = band_ink(png)

        # mobile width overflow
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(200)
        r["mobile_scroll_w"] = page.evaluate("document.documentElement.scrollWidth")
        r["mobile_viewport_w"] = page.evaluate("window.innerWidth")
        page.close()
        ctx.close()

        # deep link: a fresh page loaded with #raw-q11 should open that details
        ctx2 = browser.new_context(viewport={"width": 1280, "height": 1000})
        p2 = ctx2.new_page()
        p2.goto(URL + "#raw-q11", wait_until="load")
        p2.wait_for_timeout(300)
        r["deeplink_q11_open"] = p2.evaluate(
            "document.getElementById('raw-q11') && document.getElementById('raw-q11').open")
        p2.close()
        ctx2.close()

        # theme rendering: light / dark / default -> sample the centre pixel
        for scheme in ("light", "dark", None):
            kw = {"viewport": {"width": 1280, "height": 1000}}
            if scheme:
                kw["color_scheme"] = scheme
            c = browser.new_context(**kw)
            p = c.new_page()
            p.goto(URL, wait_until="load")
            p.wait_for_timeout(200)
            r[f"centre_lum_{scheme or 'default'}"] = centre_lum(p.screenshot())
            p.close()
            c.close()
        browser.close()
finally:
    server.terminate()

print(json.dumps(r, indent=1, ensure_ascii=False))

checks = [
    ("tiles == 3", r["tiles"] == 3, str(r["tiles"])),
    ("tile numbers 11/5/14", r["tile_numbers"] == [str(expected_counts[k]) for k in ("PASS", "PARTIAL", "FAIL")],
     str(r["tile_numbers"])),
    ("scorecard sums to rows", r["scorecard_sum"] == N, f"{r['scorecard_sum']} vs {N}"),
    ("explorer rows == 30", r["explorer_rows"] == N, str(r["explorer_rows"])),
    ("no JS errors", not r["js_errors"], str(r["js_errors"])[:200]),
    ("figures present on overview", not r["missing_on_overview"], str(r["missing_on_overview"])),
    ("figures traceable to run file", not r["figures_not_in_runfile"], str(r["figures_not_in_runfile"])),
    ("no h-overflow (1280)", r["doc_scroll_w"] <= r["viewport_w"] + 4, f"{r['doc_scroll_w']} vs {r['viewport_w']}"),
    ("no h-overflow (390)", r["mobile_scroll_w"] <= r["mobile_viewport_w"] + 4,
     f"{r['mobile_scroll_w']} vs {r['mobile_viewport_w']}"),
    ("filter FAIL -> 14 visible", r["filter_fail_visible"] == expected_counts["FAIL"] and
     r["filter_fail_label"] == f"Showing {expected_counts['FAIL']} of {N} questions",
     f"{r['filter_fail_visible']} / {r['filter_fail_label']}"),
    ("filter PASS -> 11 visible", r["filter_pass_visible"] == expected_counts["PASS"], str(r["filter_pass_visible"])),
    ("category filter works", "Showing " in r["filter_cat_list_label"] and "of 30" in r["filter_cat_list_label"],
     r["filter_cat_list_label"]),
    ("dev pane renders", r["dev_pane_visible"] and r["dev_text_len"] > 1500, str(r["dev_text_len"])),
    ("dev latency rows == 3", r["dev_latency_rows"] == 3, str(r["dev_latency_rows"])),
    ("raw pane renders", r["raw_pane_visible"] and r["raw_blocks"] == N, f"{r['raw_blocks']} blocks"),
    ("raw index rows == records", r["raw_index_rows"] == N, str(r["raw_index_rows"])),
    ("all conversation ids on page", not r["conv_ids_missing_on_page"],
     f"{len(r['conv_ids_missing_on_page'])} missing"),
    ("raw input non-empty", r["raw_first_input_len"] > 10, str(r["raw_first_input_len"])),
    ("raw output non-empty", r["raw_first_output_len"] > 40, str(r["raw_first_output_len"])),
    ("deeplink opens details", bool(r["deeplink_q11_open"]), str(r["deeplink_q11_open"])),
    ("light render is light", r["centre_lum_light"] > 200, str(r["centre_lum_light"])),
    ("dark render is dark", r["centre_lum_dark"] < 90, str(r["centre_lum_dark"])),
    ("default render is light", r["centre_lum_default"] > 200, str(r["centre_lum_default"])),
    ("no blank bands", r["min_band_ink"] > 0.004, f"min={r['min_band_ink']:.4f} mean={r['mean_band_ink']:.4f}"),
    ("screenshot non-trivial", r["screenshot_bytes"] > 60000, str(r["screenshot_bytes"])),
]
ok = True
for name, passed, detail in checks:
    print(f"{'PASS' if passed else 'FAIL'}  {name:32} {detail}")
    ok = ok and passed
print("QA VERDICT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
