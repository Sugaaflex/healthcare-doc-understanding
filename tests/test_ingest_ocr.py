import pytest

from hdu.ingest import IngestError, ingest_bytes, ingest_text, normalize_bbox
from hdu.ocr import ocr_available
from hdu.scansim import image_to_png, make_image, make_pdf

TEXT = "PROGRESS NOTE\nSUBJECTIVE: No fever. Cough persists.\nPLAN: ECG planned."


def test_txt_ingest_keeps_text_verbatim():
    pages = ingest_text(TEXT)
    assert pages[0].text == TEXT and pages[0].quality["ok"]


def test_digital_pdf_keeps_native_text_and_boxes():
    pages = ingest_bytes(make_pdf(TEXT), "x.pdf")
    p = pages[0]
    assert p.source == "pdf-native" and "No fever." in p.text
    w = next(w for w in p.words if p.text[w.start:w.end] == "fever.")
    x0, y0, x1, y1 = w.bbox
    assert 0 < x0 < x1 < p.width and 0 < y0 < y1 < p.height


def test_corrupt_pdf_rejected():
    with pytest.raises(IngestError):
        ingest_bytes(b"%PDF-not-really", "x.pdf")


def test_unreadable_image_rejected():
    with pytest.raises(IngestError):
        ingest_bytes(b"not an image", "x.png")


@pytest.mark.skipif(not ocr_available(), reason="tesseract not installed")
def test_clean_scan_ocr_recovers_text_and_boxes():
    pages = ingest_bytes(image_to_png(make_image(TEXT, "clean")), "x.png")
    assert pages[0].source == "ocr" and "No fever." in pages[0].text and pages[0].words
    assert pages[0].quality["ok"]


@pytest.mark.skipif(not ocr_available(), reason="tesseract not installed")
def test_blank_page_is_flagged_not_fabricated():
    from PIL import Image
    pages = ingest_bytes(image_to_png(Image.new("L", (800, 600), 255)), "blank.png")
    assert pages[0].text == "" and not pages[0].quality["ok"]


def test_bbox_normalisation_keeps_range_0_1000():
    assert normalize_bbox((0, 0, 1200, 1600), 1200, 1600) == [0, 0, 1000, 1000]
