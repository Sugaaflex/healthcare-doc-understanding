"""Render synthetic documents as digital PDFs or (degraded) scan images for OCR tests (section 7.7).

Planned-experiment idea adopted from synthetic-document work: render controlled pages from known text,
then degrade them, so OCR error (CER/WER) can be measured against the exact reference.
"""
from __future__ import annotations

import io
import random
import textwrap

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def wrap_lines(text: str, width: int = 90) -> list[str]:
    out: list[str] = []
    for line in text.split("\n"):
        out += textwrap.wrap(line, width) or [""]
    return out


def make_pdf(text: str, wrap: int = 90) -> bytes:
    """Digital PDF with a native text layer."""
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for line in wrap_lines(text, wrap):
        page.insert_text((50, y), line, fontsize=10, fontname="helv")
        y += 14
    data = doc.tobytes()
    doc.close()
    return data


def make_image(text: str, level: str = "clean", seed: int = 0, size: int = 22) -> Image.Image:
    """Printed-page image. level: clean | noisy (blur, noise, slight rotation, low contrast)."""
    try:
        font = ImageFont.truetype(FONT_PATH, size)
    except OSError:
        font = ImageFont.load_default()
    lines = wrap_lines(text, 75)
    w, h = 1240, max(400, 80 + (size + 10) * len(lines))
    img = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(img)
    y = 40
    for line in lines:
        d.text((50, y), line, fill=0, font=font)
        y += size + 10
    if level == "clean":
        return img
    rng = random.Random(seed)
    img = img.rotate(rng.uniform(-1.5, 1.5), expand=False, fillcolor=255, resample=Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(1.1))
    px = img.load()
    for _ in range(w * h // 40):
        x, yy = rng.randrange(w), rng.randrange(h)
        px[x, yy] = max(0, min(255, px[x, yy] + rng.randint(-90, 90)))
    img = img.point(lambda v: int(80 + v * 0.55))  # reduce contrast
    return img


def image_to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
