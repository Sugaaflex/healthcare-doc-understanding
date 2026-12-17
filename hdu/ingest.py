"""Document ingestion (report section 6.2): TXT / digital PDF / image -> evidence-preserving pages.

Every page keeps (a) canonical text, (b) per-word character offsets with page coordinates, and
(c) a page-quality record. Page quality is distinct from clinical assertion: a poor scan is flagged
for review, an unclear medical term is never silently "corrected".
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED = {".txt", ".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
MIN_NATIVE_WORDS = 3          # fewer native words -> treat the PDF page as image-only
LOW_OCR_CONFIDENCE = 60.0     # mean word confidence below this flags the page


class IngestError(Exception):
    """Unsupported or unreadable input; the UI reports this instead of inventing text."""


@dataclass
class WordBox:
    start: int
    end: int
    bbox: tuple[float, float, float, float]
    conf: float | None = None


@dataclass
class PageText:
    page_id: str
    text: str
    width: float | None = None
    height: float | None = None
    words: list[WordBox] = field(default_factory=list)
    source: str = "txt"            # txt | pdf-native | ocr
    quality: dict = field(default_factory=dict)


def normalize_bbox(bbox, width: float, height: float) -> list[int]:
    """Eq. (1): map (x0,y0,x1,y1) to a 0-1000 grid, half-up rounding; original box is kept too."""
    x0, y0, x1, y1 = bbox

    def r(v: float) -> int:
        return int(v + 0.5)

    return [r(1000 * x0 / width), r(1000 * y0 / height), r(1000 * x1 / width), r(1000 * y1 / height)]


def words_to_text(words: list[dict]) -> tuple[str, list[WordBox]]:
    """words: dicts with text, bbox, line (hashable line key), optional conf. Returns text + boxes."""
    text = ""
    boxes: list[WordBox] = []
    prev_line = None
    for w in words:
        if prev_line is not None:
            text += " " if w["line"] == prev_line else "\n"
        start = len(text)
        text += w["text"]
        boxes.append(WordBox(start, len(text), tuple(w["bbox"]), w.get("conf")))
        prev_line = w["line"]
    return text, boxes


def ingest_text(data: bytes | str, page_id: str = "1") -> list[PageText]:
    if isinstance(data, bytes):
        try:
            data = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise IngestError("text input is not valid UTF-8") from exc
    if not data.strip():
        raise IngestError("document is empty")
    return [PageText(page_id=page_id, text=data, source="txt", quality={"ok": True, "reason": "plain text"})]


def ingest_pdf(data: bytes, dpi: int = 200) -> list[PageText]:
    import pymupdf

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # corrupt / not a PDF
        raise IngestError(f"cannot open PDF: {exc}") from exc
    pages: list[PageText] = []
    for i, page in enumerate(doc, start=1):
        raw = page.get_text("words")
        if len(raw) >= MIN_NATIVE_WORDS:
            raw.sort(key=lambda w: (w[5], w[6], w[7]))  # block, line, word number
            words = [{"text": w[4], "bbox": w[:4], "line": (w[5], w[6])} for w in raw]
            text, boxes = words_to_text(words)
            pages.append(PageText(str(i), text, page.rect.width, page.rect.height, boxes, "pdf-native",
                                  {"ok": True, "reason": "native text layer"}))
        else:
            from .ocr import ocr_pil

            pix = page.get_pixmap(dpi=dpi)
            from PIL import Image

            img = Image.open(io.BytesIO(pix.tobytes("png")))
            pages.append(ocr_pil(img, page_id=str(i)))
    if not pages:
        raise IngestError("PDF has no pages")
    return pages


def ingest_image(data: bytes) -> list[PageText]:
    from PIL import Image, UnidentifiedImageError

    from .ocr import ocr_pil

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise IngestError(f"cannot read image: {exc}") from exc
    return [ocr_pil(img, page_id="1")]


def ingest_bytes(data: bytes, filename: str) -> list[PageText]:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED:
        raise IngestError(f"unsupported format '{ext or filename}'. Supported: {', '.join(sorted(SUPPORTED))}")
    if ext == ".txt":
        return ingest_text(data)
    if ext == ".pdf":
        return ingest_pdf(data)
    return ingest_image(data)


def ingest_path(path: str | Path) -> list[PageText]:
    p = Path(path)
    return ingest_bytes(p.read_bytes(), p.name)
