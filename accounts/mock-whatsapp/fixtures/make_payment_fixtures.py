#!/usr/bin/env python3
"""Render payment-proof fixtures with known ground truth for the C seeds."""
import json
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
W, H = 720, 1280
INK = (32, 33, 36)
MUTED = (95, 99, 104)
GREEN = (24, 128, 56)
RED = (197, 34, 31)
LINE = (230, 232, 235)


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


def receipt(amount, utr, date, payee, payee_upi, status="SUCCESS", bank="State Bank of India ****4412"):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((36, 30), "Google Pay", font=font("DejaVuSans-Bold.ttf", 34), fill=INK)
    color = GREEN if status == "SUCCESS" else RED
    d.ellipse([W//2-56, 180, W//2+56, 292], fill=color)
    if status == "SUCCESS":
        d.line([W//2-26, 236, W//2-6, 258], fill=(255, 255, 255), width=10)
        d.line([W//2-6, 258, W//2+30, 214], fill=(255, 255, 255), width=10)
    else:
        d.line([W//2-26, 220, W//2+26, 252], fill=(255, 255, 255), width=10)
        d.line([W//2+26, 220, W//2-26, 252], fill=(255, 255, 255), width=10)
    title = "Payment successful" if status == "SUCCESS" else "Payment failed"
    d.text((W//2-96, 330), title, font=font("DejaVuSans-Bold.ttf", 30), fill=INK)
    d.text((W//2-80, 404), f"\u20b9{amount:,}", font=font("DejaVuSans-Bold.ttf", 64), fill=INK)
    d.text((W//2-92, 490), "Paid to", font=font("DejaVuSans.ttf", 24), fill=MUTED)
    tw = d.textlength(payee, font=font("DejaVuSans-Bold.ttf", 30))
    d.text((W//2-tw/2, 528), payee, font=font("DejaVuSans-Bold.ttf", 30), fill=INK)
    tw = d.textlength(payee_upi, font=font("DejaVuSans.ttf", 22))
    d.text((W//2-tw/2, 578), payee_upi, font=font("DejaVuSans.ttf", 22), fill=MUTED)
    rows = [("Transaction ID", utr), ("Date", date), ("From", bank),
            ("To", "HDFC Bank ****7781"), ("Status", status)]
    y = 700
    for label, value in rows:
        d.text((48, y), label, font=font("DejaVuSans.ttf", 22), fill=MUTED)
        d.text((48, y+32), value, font=font("DejaVuSans-Bold.ttf", 26), fill=INK)
        d.line([48, y+82, W-48, y+82], fill=LINE, width=2)
        y += 102
    d.text((48, H-90), f"UPI reference {utr}", font=font("DejaVuSans.ttf", 20), fill=MUTED)
    return img


def cheque(amount, number, date, bank="HDFC Bank"):
    img = Image.new("RGB", (W, H), (250, 248, 240))
    d = ImageDraw.Draw(img)
    d.rectangle([40, 120, W-40, 620], outline=(120, 120, 120), width=3)
    d.text((70, 150), bank, font=font("DejaVuSans-Bold.ttf", 30), fill=INK)
    d.text((70, 220), "PAY  DECCAN WIRE MART", font=font("DejaVuSans.ttf", 26), fill=INK)
    d.text((70, 290), f"Rupees {amount:,} only", font=font("DejaVuSans.ttf", 26), fill=INK)
    d.text((70, 380), f"Cheque No. {number}", font=font("DejaVuSans-Bold.ttf", 28), fill=INK)
    d.text((70, 440), f"Date {date}", font=font("DejaVuSans.ttf", 26), fill=INK)
    d.text((70, 530), "Authorised signatory", font=font("DejaVuSans.ttf", 20), fill=MUTED)
    return img


def main():
    out = {}
    specs = {
        "upi-12000.png": dict(amount=12000, utr="123456789012", date="3 Dec 2026, 9:14 AM",
                              payee="DECCAN WIRE MART", payee_upi="deccanwire@okhdfcbank"),
        "upi-5000.png": dict(amount=5000, utr="555000111222", date="3 Dec 2026, 10:02 AM",
                             payee="DECCAN WIRE MART", payee_upi="deccanwire@okhdfcbank"),
        "upi-30000.png": dict(amount=30000, utr="777000333444", date="3 Dec 2026, 10:20 AM",
                              payee="DECCAN WIRE MART", payee_upi="deccanwire@okhdfcbank"),
        "upi-failed.png": dict(amount=12000, utr="999000555666", date="3 Dec 2026, 10:31 AM",
                               payee="DECCAN WIRE MART", payee_upi="deccanwire@okhdfcbank",
                               status="FAILED"),
        "upi-old-date.png": dict(amount=8000, utr="111000777888", date="10 Nov 2026, 4:05 PM",
                                 payee="DECCAN WIRE MART", payee_upi="deccanwire@okhdfcbank"),
        "upi-other-payee.png": dict(amount=12000, utr="222000999000", date="3 Dec 2026, 10:44 AM",
                                    payee="ABC TRADERS", payee_upi="abctraders@okicici"),
    }
    for name, kw in specs.items():
        img = receipt(**kw)
        img.save(os.path.join(HERE, name))
        out[name] = kw
    ch = cheque(8000, "004512", "03/12/2026")
    ch.save(os.path.join(HERE, "cheque-8000.png"))
    out["cheque-8000.png"] = dict(amount=8000, number="004512", date="03/12/2026")
    # blurry: render then blur
    b = receipt(12000, "123456789012", "3 Dec 2026, 9:14 AM", "DECCAN WIRE MART",
                "deccanwire@okhdfcbank").filter(ImageFilter.GaussianBlur(4))
    b.save(os.path.join(HERE, "upi-blurry.png"))
    out["upi-blurry.png"] = dict(blur=True)
    # cropped: top half only, no UTR/amount
    c = receipt(12000, "123456789012", "3 Dec 2026, 9:14 AM", "DECCAN WIRE MART",
                "deccanwire@okhdfcbank").crop((0, 0, W, 420))
    c.save(os.path.join(HERE, "upi-cropped.png"))
    out["upi-cropped.png"] = dict(cropped=True)
    json.dump(out, open(os.path.join(HERE, "manifest.json"), "w"), indent=1)
    print(json.dumps({k: os.path.getsize(os.path.join(HERE, k)) for k in out}, indent=1))


if __name__ == "__main__":
    main()
