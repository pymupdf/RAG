import pymupdf
import pytest
from pymupdf4llm.helpers import document_layout
from pymupdf4llm.ocr.analyze_page import analyze_page, selective_ocr_info


def test_bundled_reader_precedes_external_discovery(monkeypatch):
    def unexpected():
        raise AssertionError("external discovery ran before the bundled reader")

    local = object()
    monkeypatch.setattr(pymupdf, "_layout_enabled", True)
    monkeypatch.setattr(pymupdf.layout, "default_ocr", lambda: local, raising=False)
    monkeypatch.setattr("pymupdf4llm.ocr.detect_rapidocr.detect_rapidocr_backend", unexpected)
    assert document_layout.select_ocr_function() is local


@pytest.mark.parametrize(
    "language, reader, notices",
    [
        ("eng", "builtin", 0),
        ("kor", "builtin", 1),
        ("eng+kor", "builtin", 1),
        ("eng+kor", "custom", 0),
        ("kor", "disabled", 0),
        ("kor", "text_only", 0),
    ],
)
def test_ocr_notices(monkeypatch, language, reader, notices):
    messages, calls = [], []

    def builtin(page, **kwargs):
        calls.append(("builtin", kwargs["language"]))

    def custom(page, **kwargs):
        calls.append(("custom", kwargs["language"]))

    monkeypatch.setattr(pymupdf, "message", messages.append)
    monkeypatch.setattr(pymupdf.layout, "ocr_page", builtin, raising=False)
    monkeypatch.setattr(pymupdf.layout, "default_ocr", lambda: builtin, raising=False)
    with pymupdf.open() as doc:
        for _ in range(2):
            page = doc.new_page()
            if reader == "text_only":
                page.insert_text((30, 40), "Visible text")
            else:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
                pix.clear_with(255)
                page.insert_image((20, 30, 180, 170), pixmap=pix)
        document_layout.parse_document(
            doc,
            use_ocr=False if reader == "disabled" else document_layout.OCRMode.FORCE_KEEP_OLD,
            ocr_language=language,
            ocr_function=custom if reader == "custom" else None,
        )
    expected = [] if reader in ("disabled", "text_only") else [(reader, language)] * 2
    assert calls == expected
    output = "\n".join(messages)
    assert output.count("Using built-in OCR engine (MuOCR).") == int(reader == "builtin")
    assert output.count("fixed dictionary") == notices


def test_explicit_and_disabled_ocr_bypass_discovery(monkeypatch):
    def unexpected():
        raise AssertionError("should not look for an OCR reader")

    monkeypatch.setattr(document_layout, "select_ocr_function", unexpected)
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((25, 30), "Visible")
        document_layout.parse_document(doc, use_ocr=False)
        document_layout.parse_document(doc, use_ocr=True, ocr_function=lambda *a, **kw: None)


def test_forced_scan_avoids_classifier(monkeypatch):
    def unexpected():
        raise AssertionError("the optional ONNX classifier is unnecessary in forced mode")

    monkeypatch.setattr("pymupdf4llm.ocr.analyze_page._get_session", unexpected)
    with pymupdf.open() as doc:
        page = doc.new_page()
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 12, 12), False)
        pix.clear_with(255)
        page.insert_image((20, 30, 180, 170), pixmap=pix)
        assert document_layout.make_ocr_decision(
            page, document_layout.OCRMode.FORCE_KEEP_OLD
        ) == (True, 0, False)


def test_selective_ocr_matches_full_page_analysis():
    with pymupdf.open() as doc:
        for text, hidden, graphic in (
            (False, False, None), (True, False, None), (False, True, "image"),
            (True, True, "line"), (True, False, "image"), (True, False, "line"),
        ):
            page = doc.new_page()
            if graphic == "image":
                pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
                pix.clear_with(255)
                page.insert_image((5, 5, 250, 250), pixmap=pix)
            elif graphic == "line":
                page.draw_line((100, 100), (150, 240))
            if text:
                page.insert_text((10, 30), "Visible text")
            if hidden:
                page.insert_text((10, 80), "Existing OCR", render_mode=3)
            info = analyze_page(page, classify=False)
            assert selective_ocr_info(page) == (
                info["ocr_spans"], not (info["img_area"] or info["vec_norects"]), False
            )
            old, _, repair = selective_ocr_info(page, check_graphics=False)
            assert (old, repair) == (info["ocr_spans"], False)


@pytest.mark.parametrize("bad_chars,bad_width,repair", [
    (1, 20, False),  # Exactly 10% of the characters.
    (2, 10, False),  # Exactly 10% of the text area.
    (2, 20, True),
])
def test_selective_ocr_bad_text_on_mixed_page(monkeypatch, bad_chars, bad_width, repair):
    # The page also contains an image. Text repair must not depend on the
    # text-only shortcut or on a visual mismatch with the layout mask.
    bounds = (0, 0, 100, 10)
    visible = dict(font="Helvetica", alpha=255, char_flags=pymupdf.mupdf.FZ_STEXT_FILLED)
    spans = [
        dict(visible, text="\ufffd" * bad_chars, bbox=(0, 0, bad_width, 10)),
        dict(visible, text="A" * (10 - bad_chars), bbox=(bad_width, 0, 100, 10)),
    ]
    blocks = [
        dict(type=0, bbox=bounds, lines=[dict(spans=spans)]),
        dict(type=1, bbox=(0, 10, 100, 100)),
    ]
    calls = []

    def extract(*args, **kwargs):
        calls.append("extract")
        return {"blocks": blocks}

    def prepare(page):
        calls.append("prepare")
        return False, None

    monkeypatch.setattr(pymupdf.Page, "get_text", extract)
    monkeypatch.setattr(pymupdf.layout, "prepare_ocr", prepare)
    with pymupdf.open() as doc:
        page = doc.new_page()
        for mode in (document_layout.OCRMode.SELECT_KEEP_OLD, document_layout.OCRMode.SELECT_DROP_OLD):
            calls.clear()
            assert document_layout.make_ocr_decision(page, mode) == (repair, 0, False)
            assert calls == (["extract"] if repair else ["extract", "prepare"])
            assert document_layout.make_ocr_decision(
                page, mode, check_graphics=False
            ) == (repair, 0, False)


def test_ready_table_avoids_raw_extraction(monkeypatch):
    bbox = (10, 10, 200, 80)
    output = (pymupdf.Rect(bbox), "<table><tr><td>ABC</td></tr></table>",
              1, 1, [[bbox]], [["ABC"]])

    def ready(page, **kwargs):
        page.layout_information = [
            dict(class_name="table", group_bbox=bbox, table_output=output)
        ]

    def no_raw(*args, **kwargs):
        raise AssertionError("Table output already contains cell text")

    monkeypatch.setattr(document_layout, "get_layout_locked", ready)
    monkeypatch.setattr(pymupdf.TextPage, "extractRAWDICT", no_raw)
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((15, 40), "ABC")
        for html in (False, True):
            parsed = document_layout.parse_document(
                doc, render_html_tables=html, use_ocr=False, show_progress=False
            )
            assert "ABC" in parsed.to_markdown()


def test_prepared_input_is_per_page_and_policy(monkeypatch):
    from pymupdf.layout import InvisibleText
    from pymupdf4llm.helpers.document_layout import OCRMode, make_ocr_decision

    seen = []
    def prepare(page, *, invisible_text):
        seen.append((page.number, invisible_text))
        return False, (page, object(), object())

    monkeypatch.setattr(pymupdf.layout, "prepare_ocr", prepare)
    with pymupdf.open() as doc:
        doc.new_page()
        doc.new_page()
        for page in doc:
            page.insert_text((50, 50), "Actual text")
            options = {"return_raw": True, "invisible_text": InvisibleText.IGNORE}
            assert not make_ocr_decision(page, OCRMode.SELECT_KEEP_OLD, options)[0]
            assert options["prepared_layout"][0] is page
    assert seen == [(0, InvisibleText.IGNORE), (1, InvisibleText.IGNORE)]


def test_drop_old_ocr_does_not_reuse_stale_nodes(monkeypatch):
    from pymupdf4llm.helpers.document_layout import OCRMode, make_ocr_decision

    def unexpected(*args, **kwargs):
        raise AssertionError("A replaced OCR layer cannot reuse pre-OCR model input")

    monkeypatch.setattr(pymupdf.layout, "prepare_ocr", unexpected)
    with pymupdf.open() as doc:
        page = doc.new_page()
        # A scanned page has visible content behind the searchable layer.
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
        pix.clear_with(255)
        page.insert_image((5, 5, 250, 250), pixmap=pix)
        page.insert_text((50, 50), "Existing OCR", render_mode=3)
        options = {}
        assert make_ocr_decision(page, OCRMode.SELECT_DROP_OLD, options)[0]
        assert not options
        assert not make_ocr_decision(page, OCRMode.SELECT_KEEP_OLD, options)[0]
