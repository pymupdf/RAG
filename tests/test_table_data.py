"""Check provider projections independently of HTML and the old grid path."""

import json
from types import SimpleNamespace

import pymupdf
import pytest

from pymupdf4llm.helpers.document_layout import get_table_details


def test_pipe_table_uses_no_html_or_pdf(monkeypatch):
    table = pytest.importorskip("pymupdf._table_data")
    data = table.TableData((0, 0, 70, 25), (
        table.TableCell(0, 0, "Item", column_header=True),
        table.TableCell(1, 0, "X|Y", (2, 5, 20, 18),
                        spans=(table.CellTextSpan("X|Y", bold=True),)),
    ))
    monkeypatch.setattr(table.TableData, "to_html", lambda _: pytest.fail("Unexpected HTML"))
    details = get_table_details(dict(table_output=data, group_bbox=data.bbox), None)
    assert details.markdown == "|Item|\n|---|\n|**X\\|Y**|\n\n"
    assert details.extract == [["Item"], ["X|Y"]]
    assert json.loads(json.dumps(vars(details)))["cells"][1][0] == [2, 5, 20, 18]
    details.extract[1][0] = "edited"
    assert data.extract()[1][0] == "X|Y"


def test_six_item_provider_keeps_legacy_markdown_styles():
    if not hasattr(pymupdf.table, "_layout_table_markdown"):
        pytest.skip("requires provider-aware core")
    bbox = (0, 0, 30, 20)
    legacy = (bbox, "<table/>", 1, 1, [[bbox]], [["1"]])
    cell = SimpleNamespace(row=0, col=0, row_span=1, col_span=1, column_header=False,
                           row_header=False, text="1", inline_html="<strong>1</strong>")
    details = get_table_details(dict(group_bbox=bbox, table_output=legacy, table_cells=[cell]), None)
    assert "**1**" in details.markdown
