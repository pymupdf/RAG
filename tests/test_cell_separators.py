import pymupdf
import pytest

from pymupdf4llm.helpers.utils import extract_cells


def _table_blocks(text):
    # The comma's ink is mostly below the first row, unlike the digits on
    # the same baseline (issue #542).
    chars = []
    for i, c in enumerate(text):
        y0, y1 = (6, 9) if c in ",." else (1, 8)
        chars.append({"c": c, "bbox": (i * 4, y0, i * 4 + 4, y1)})
    bbox = (0, 1, len(text) * 4, 9)
    span = dict(bbox=bbox, chars=chars, flags=pymupdf.TEXT_FONT_BOLD, char_flags=0)
    line = dict(bbox=bbox, dir=(1, 0), spans=[span])
    return [dict(bbox=bbox, lines=[line])]


@pytest.mark.parametrize("amount", ["$1,025", "10.25"])
@pytest.mark.parametrize("markdown", [False, True])
def test_numeric_separator_stays_in_row(amount, markdown):
    blocks = _table_blocks(amount)
    expected = f"**{amount}**" if markdown else amount
    assert extract_cells(blocks, (0, 0, 24, 7), markdown) == expected
    assert extract_cells(blocks, (0, 7, 24, 14), markdown) == ""


def test_cell_clips_columns_and_keeps_non_numeric_punctuation():
    blocks = _table_blocks("1,25")
    assert extract_cells(blocks, (8, 0, 16, 7)) == "25"
    assert extract_cells(_table_blocks("A,B"), (0, 7, 12, 14)) == ","
