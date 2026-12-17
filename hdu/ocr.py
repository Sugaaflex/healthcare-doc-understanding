"""Tesseract OCR wrapper that keeps word boxes, confidences and a page-quality gate."""
from __future__ import annotations

import shutil

from .ingest import LOW_OCR_CONFIDENCE, IngestError, PageText, words_to_text


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_pil(img, page_id: str = "1", lang: str = "eng", deskew: bool = False) -> PageText:
    """OCR a PIL image. Deskew is off by default (report: apply only when measured to help)."""
    if not ocr_available():
        raise IngestError("OCR requested but the 'tesseract' binary is not installed; "
                          "install tesseract-ocr or supply a digital PDF / TXT")
    import pytesseract

    img = img.convert("L")
    data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
    words = []
    confs = []
    for i, txt in enumerate(data["text"]):
        txt = txt.strip()
        if not txt:
            continue
        conf = float(data["conf"][i])
        l, t, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        words.append({"text": txt, "bbox": (l, t, l + w, t + h), "line": (data["block_num"][i],
                      data["par_num"][i], data["line_num"][i]), "conf": conf})
        if conf >= 0:
            confs.append(conf)
    text, boxes = words_to_text(words)
    mean_conf = sum(confs) / len(confs) if confs else 0.0
    ok = bool(words) and mean_conf >= LOW_OCR_CONFIDENCE
    reason = "ok" if ok else ("no text recognised" if not words else f"low OCR confidence ({mean_conf:.0f})")
    return PageText(page_id, text, float(img.width), float(img.height), boxes, "ocr",
                    {"ok": ok, "mean_confidence": round(mean_conf, 1), "reason": reason})
