from types import SimpleNamespace

import pymupdf
from pymupdf4llm.helpers import document_layout


def test_nested_table_html_survives_reading_order(monkeypatch):
    # A small table inside the coarse bounds of a larger table is emitted
    # through the parent after reading order removes the contained box.
    def group(bbox, text):
        html = f"<table><tr><td>{text}</td></tr></table>"
        return dict(class_name="table", group_bbox=bbox,
                    table_output=(pymupdf.Rect(bbox), html, 1, 1, [[bbox]], [[text]]))

    def layout(page, **kwargs):
        page.layout_information = [
            group((20, 20, 460, 550), "Quarterly data"),
            group((250, 410, 455, 480), "Annual trends"),
        ]

    monkeypatch.setattr(document_layout, "get_layout_locked", layout)
    monkeypatch.setattr(pymupdf, "_layout_enabled", True)
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((30, 40), "Report")
        parsed = document_layout.parse_document(
            doc, render_html_tables=True, use_ocr=False, show_progress=False
        )
        md = parsed.to_markdown()
        assert md.count("<table>") == 2
        assert md.count("Quarterly data") == md.count("Annual trends") == 1


def test_legacy_table_grids_share_one_raw_extraction(monkeypatch):
    def layout(page, **kwargs):
        grid = SimpleNamespace(h_lines=[], v_lines=[])
        page.layout_information = [
            dict(class_name="table", group_bbox=(10, y, 200, y + 70), table_grid=grid)
            for y in (10, 100)
        ]

    calls = []
    extract = pymupdf.TextPage.extractRAWDICT

    def record(self, *args, **kwargs):
        calls.append(True)
        return extract(self, *args, **kwargs)

    monkeypatch.setattr(document_layout, "get_layout_locked", layout)
    monkeypatch.setattr(pymupdf.TextPage, "extractRAWDICT", record)
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((15, 40), "First")
        page.insert_text((15, 130), "Second")
        parsed = document_layout.parse_document(
            doc, render_html_tables=False, use_ocr=False, show_progress=False
        )
        assert len(calls) == 1
        md = parsed.to_markdown()
        assert "First" in md and "Second" in md


def test_model_markdown_and_html_use_the_same_cells(monkeypatch):
    bbox = (10, 10, 250, 130)
    texts = [["Total", None], ["A|B", "2\n3"], ["x", None]]
    html = '<table><tr><th colspan="2">Total</th></tr><tr><td>A|B</td><td>2<br>3</td></tr><tr><td>x</td><td></td></tr></table>'
    output = (pymupdf.Rect(bbox), html, 3, 2, [[bbox, None], [bbox, bbox], [bbox, None]], texts)
    cells = [SimpleNamespace(row=0, col=0, row_span=1, col_span=2, column_header=True,
                             row_header=False)]

    def layout(page, **kwargs):
        page.layout_information = [
            dict(class_name="table", group_bbox=bbox, table_output=output, table_cells=cells)
        ]

    def unexpected(*args, **kwargs):
        raise AssertionError("A complete model table needs no PDF cell reconstruction")

    monkeypatch.setattr(document_layout, "get_layout_locked", layout)
    monkeypatch.setattr(pymupdf, "_layout_enabled", True)
    monkeypatch.setattr(pymupdf.TextPage, "extractRAWDICT", unexpected)
    monkeypatch.setattr(pymupdf.Page, "find_tables", unexpected)
    monkeypatch.setattr(document_layout.utils, "extract_cells", unexpected)
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((15, 50), "A|B")
        for use_html in (False, True):
            parsed = document_layout.parse_document(
                doc, render_html_tables=use_html, use_ocr=False, show_progress=False
            )
            content = parsed.to_markdown()
            table = next(b.table for b in parsed.pages[0].boxes if b.boxclass == "table")
            assert table["extract"] == texts
            if use_html:
                assert html in content and table["markdown"] is None
            else:
                assert "|Total||\n|---|---|\n|A\\|B|2<br>3|\n|x||" in content
                assert "<table>" not in content
