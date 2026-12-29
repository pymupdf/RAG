from types import SimpleNamespace

import pymupdf
import pytest

from pymupdf4llm.helpers import document_layout as dl


def document(*boxes):
    page = dl.PageLayout(1, 300, 400, list(boxes))
    return dl.ParsedDocument(page_count=1, pages=[page], toc=[], metadata={})


def test_chunk_bounds_use_assigned_lines_only(monkeypatch):
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=300, height=400)
        page.insert_text((40, 80), "First line")
        page.insert_text((40, 104), "Second line")
        blocks = page.get_text("dict", flags=dl.FLAGS)["blocks"]
        lines = dl.get_raw_lines(textpage=None, blocks=blocks, clip=pymupdf.Rect(10, 50, 200, 120))
    assert len(lines) == 2
    box = dl.LayoutBox(10, 50, 200, 120, "text",
                       textlines=[{"bbox": r, "spans": spans} for r, spans in lines])
    doc = document(box)
    expected = tuple(pymupdf.IRect(10, lines[0][0].y0, 200, lines[1][0].y1))
    assert 50 < expected[1] < expected[3] < 120

    for render in (doc.to_markdown, doc.to_text):
        monkeypatch.setattr(pymupdf, "layout", None, raising=False)
        original, = render(page_chunks=True)
        assert original["page_boxes"][0]["bbox"] == (10, 50, 200, 120)
        original["page_boxes"][0]["bbox"] = expected
        before = doc.to_json()
        monkeypatch.setattr(pymupdf, "layout", SimpleNamespace(get_runtime=None))
        assert render(page_chunks=True) == [original]
        assert render() == original["text"]
        assert doc.to_json() == before


def test_chunk_bounds_preserve_types_offsets_and_clip(monkeypatch):
    monkeypatch.setattr(pymupdf, "layout", SimpleNamespace(get_runtime=None), raising=False)
    classes = ("title", "table", "formula", "picture", "unknown", "page-footer")
    lines = [{"bbox": (0, 45, 120, 55)}, {"bbox": (30, 5, 80, 24)}]
    doc = document(*(dl.LayoutBox(10, 10, 100, 60, kind, textlines=lines)
                     for kind in classes))
    chunk = dl.make_page_chunk(doc, doc.pages[0], "abcde", [1, 2, 3, 4, 5, 5])
    assert chunk["page_boxes"] == [
        {"index": i, "class": kind, "pos": (i, min(i + 1, 5)),
         "bbox": (10, 10, 100, 55 if i == 0 else 60)}
        for i, kind in enumerate(classes)
    ]


@pytest.mark.parametrize("line", [
    {}, {"bbox": ()}, {"bbox": (10, 20, 80, 20)},
    {"bbox": (10, 70, 80, 90)}, {"bbox": (110, 20, 120, 50)},
    {"bbox": (10, float("nan"), 80, 50)},
])
def test_incomplete_lines_keep_whole_box(line):
    box = dl.LayoutBox(10, 10, 100, 60, "text")
    assert dl._chunk_bbox(box, True) == (10, 10, 100, 60)
    box.textlines = [{"bbox": (20, 20, 80, 40)}, line]
    assert dl._chunk_bbox(box, True) == (10, 10, 100, 60)
