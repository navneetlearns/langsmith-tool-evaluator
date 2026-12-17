#!/usr/bin/env python3
"""Render a legible UPI payment screenshot with known ground truth."""
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
BG = (255, 255, 255)
INK = (32, 33, 36)
MUTED = (95, 99, 104)
GREEN = (24, 128, 56)
BLUE = (26, 115, 232)

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

# Google Pay-like header
d.rectangle([0, 0, W, 96], fill=BG)
d.text((36, 30), "Google Pay", font=font("DejaVuSans-Bold.ttf", 34), fill=INK)
d.ellipse([W-84, 26, W-44, 66], outline=MUTED, width=3)
d.text((W-72, 34), "?", font=font("DejaVuSans-Bold.ttf", 24), fill=MUTED)

# Success mark
d.ellipse([W//2-56, 180, W//2+56, 292], fill=GREEN)
d.line([W//2-26, 236, W//2-6, 258], fill=BG, width=10)
d.line([W//2-6, 258, W//2+30, 214], fill=BG, width=10)

d.text((W//2-70, 330), "Payment successful", font=font("DejaVuSans-Bold.ttf", 30), fill=INK)
d.text((W//2-96, 404), "\u20b912,000", font=font("DejaVuSans-Bold.ttf", 64), fill=INK)
d.text((W//2-92, 490), "Paid to", font=font("DejaVuSans.ttf", 24), fill=MUTED)
d.text((W//2-168, 528), "DECCAN WIRE MART", font=font("DejaVuSans-Bold.ttf", 30), fill=INK)
d.text((W//2-110, 578), "deccanwire@okhdfcbank", font=font("DejaVuSans.ttf", 22), fill=MUTED)

# Details block
y = 700
rows = [
    ("Transaction ID", "123456789012"),
    ("Date", "3 Dec 2026, 9:14 AM"),
    ("From", "State Bank of India ****4412"),
    ("To", "HDFC Bank ****7781"),
    ("Status", "SUCCESS"),
]
for label, value in rows:
    d.text((48, y), label, font=font("DejaVuSans.ttf", 22), fill=MUTED)
    d.text((48, y+32), value, font=font("DejaVuSans-Bold.ttf", 26), fill=INK)
    d.line([48, y+82, W-48, y+82], fill=(230, 232, 235), width=2)
    y += 102

# Footer
d.text((48, H-90), "UPI reference 123456789012", font=font("DejaVuSans.ttf", 20), fill=MUTED)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "upi-12000.png")
img.save(out, "PNG")
print(out, os.path.getsize(out), "bytes")
