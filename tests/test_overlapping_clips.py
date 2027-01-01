from copy import deepcopy

import pymupdf
from pymupdf4llm.helpers.get_text_lines import get_raw_lines


def test_overlapping_clips_preserve_source_spans():
    def span(text, bbox):
        return dict(text=text, bbox=bbox, font="Helvetica", size=10, flags=0,
                    char_flags=16, alpha=255, chars=[{"c": text}])

    spans = [span("A", (10, 10, 15, 20)), span("B", (15, 10, 20, 20)),
             span("C", (45, 10, 50, 20))]
    bbox = (10, 10, 50, 20)
    blocks = [dict(bbox=bbox, lines=[dict(bbox=bbox, dir=(1, 0), spans=spans)])]
    original = deepcopy(blocks)
    for clip in (pymupdf.Rect(8, 8, 30, 22), pymupdf.Rect(9, 9, 40, 21)):
        (_, merged), = get_raw_lines(blocks=blocks, clip=clip)
        assert [s["text"] for s in merged] == ["AB"]
        assert merged[0]["bbox"] == pymupdf.Rect(10, 10, 20, 20)
        assert merged[0]["chars"] == [{"c": "A"}, {"c": "B"}]
        assert blocks == original
