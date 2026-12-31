"""Exercise the full OCR callback without downloading a recognition engine."""

import pymupdf
import pytest

from pymupdf4llm.ocr import exec_ocr_interface as ocr
from pymupdf4llm.ocr.get_culled_pixmap import pixmap_is_empty


def _page(doc, rotation):
    page = doc.new_page(width=420, height=480)
    page.draw_rect((20, 40, 100, 70), fill=(0, 0, 0))
    page.insert_text((12, 20), "Existing text")
    page.set_rotation(rotation)
    return page


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_one_commit_preserves_ocr_text_and_placement(monkeypatch, rotation):
    entries = []
    for i, text in enumerate(["First", "   ", "한국어", "multi\nline"] * 6):
        y = 30 + 14 * i
        entries.append(([(30, y), (170, y), (170, y + 10), (30, y + 10)], text, 1))

    with pymupdf.open() as doc:
        old = _page(doc, rotation)
        old.insert_font(fontname=ocr.FONTNAME, fontbuffer=ocr.FONT.buffer)
        for box, text, _ in entries:
            if text.strip():
                rect = pymupdf.Rect(box[0], box[2])
                old.insert_text(
                    rect.bl + (0, -0.2 * rect.height),
                    text,
                    fontsize=rect.height,
                    fontname=ocr.FONTNAME,
                    morph=(rect.bl, ocr.adjust_width(text, rect.height, rect)),
                )
        expected = old.get_text("words")
        pixels = old.get_pixmap().digest

    with pymupdf.open() as doc:
        page = _page(doc, rotation)
        calls = []
        original = pymupdf.Page.wrap_contents

        def record(page):
            calls.append(page.number)
            return original(page)

        monkeypatch.setattr(pymupdf.Page, "wrap_contents", record)
        ocr.exec_ocr_full(page, lambda img: entries, dpi=72)
        assert calls == [0]
        assert page.get_text("words") == expected
        assert page.get_pixmap().digest == pixels


def test_blank_ocr_does_not_append_stream():
    with pymupdf.open() as doc:
        page = _page(doc, 0)
        before = page.get_contents()
        ocr.exec_ocr_full(
            page, lambda img: [([(10, 10), (50, 30)], "   ", 1)], dpi=72
        )
        assert page.get_contents() == before


def test_empty_mask_keeps_text_for_recognition():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((30, 40), "Visible glyphs")
        display = page.get_displaylist()
        pix, empty = ocr.get_pixmap(display, dpi=72, rects=[])
        assert not empty
        assert pix.digest == page.get_pixmap().digest
        _, empty = ocr.get_pixmap(display, dpi=72)
        assert empty


def test_explicit_empty_threshold():
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2, 2), False)
    pix.clear_with(250)
    assert pixmap_is_empty(pix)
    assert not pixmap_is_empty(pix, threshold=251)
    pix.set_pixel(1, 1, (255, 255, 255))
    assert not pixmap_is_empty(pix)


@pytest.mark.parametrize(
    "color", [(0, 0, 0), (127, 127, 127), (15, 80, 210), (255, 255, 255)]
)
@pytest.mark.parametrize("change_last_pixel", [False, True])
def test_only_exactly_uniform_images_skip_ocr(color, change_last_pixel):
    with pymupdf.open() as doc:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 400, 300), False)
        pix.set_rect(pix.irect, color)
        if change_last_pixel:
            r, g, b = color
            pix.set_pixel(399, 299, (r, g, b ^ 1))

        page = doc.new_page(width=400, height=300)
        page.insert_image(page.rect, pixmap=pix)
        page.insert_text((10, 20), "Digital text")
        calls = []
        ocr.exec_ocr_full(page, lambda img: calls.append(img.shape) or [], dpi=72)
        assert calls == ([(300, 400, 3)] if change_last_pixel else [])
        assert page.get_text().strip() == "Digital text"
