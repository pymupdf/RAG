import difflib
import os

import pymupdf4llm
import pymupdf


def _check_vigraph(expected, actual):
    # The original picture on page 2 combined two columns and repeated
    # part of the paragraph below the table. ViGraph reads each column.
    start = "--- end of page.page_number=1 ---"
    end = "--- end of page.page_number=2 ---"
    before, rest = actual.split(start)
    page, after = rest.split(end)
    ref_before, ref_rest = expected.split(start)
    ref_page, ref_after = ref_rest.split(end)
    assert before == ref_before
    # The caption on page 4 is a separate paragraph.
    assert after == ref_after.replace(" **Scheme 6.", " \n\n**Scheme 6.")
    assert "chemrxiv-2025-5xsl9" not in actual

    def lines(text):
        return [line for line in text.splitlines() if line.strip()]

    (picture, scheme2_text, intro, scope, scheme3, title, _, _, discussion,
     note, conclusion, scheme2) = lines(ref_page)
    body = lines(page)
    assert len(body) == 22
    assert body[:2] == [intro, title]
    assert [cell.split("<br>")[-1] for cell in body[2].strip("|").split("|")] == [
        "entry", "1", "base", "X", "Y", "1a", "2aa", "3a",
    ]
    assert body[3:11] == [
        "|---|---|---|---|---|---|---|---|",
        "|1|**1a**|TMSCH2K|1.5|1.5|14|72|7|",
        "|2|**1a**|TMSCH2K|2.0|1.5|<1|87|5|",
        "|3|**1a**|TMSCH2K|2.0|1.3|<1|89 (92)_<sup>c</sup>_|6|",
        "|4|**1a**|TMSCH2K|2.0|2.0|<1|90|6|",
        "|5|**1a**|_t_BuLi|2.0|1.3|95|0|0|",
        "|6|**1a**|_t_BuLi/HMPA|2.0|1.3|28|0|48|",
        "|7_<sup>d</sup>_|**1a**|_t_BuLi/HMPA|2.0|1.3|19|0|5|",
    ]
    assert body[11].startswith("> _a_ Reaction conditions:")
    assert body[11].endswith("benzophenone was conducted at 0 °C. ")
    assert page.count("We next examined the influence") == 1
    assert body[12:19] == [discussion, scheme2, picture, scheme2_text, scope, scheme3, picture]
    assert body[19].startswith("TMSCH2K (2 equiv) OTBS")
    assert body[19].endswith("<!-- End of picture text -->")
    assert body[20:] == [note, conclusion]


def test_footer_requires_matching_pages_on_both_sides(monkeypatch):
    from pymupdf4llm.helpers import document_layout as dl

    monkeypatch.setattr(pymupdf.layout, "page_table_data", object(), raising=False)
    monkeypatch.setattr(dl, "text_to_md", lambda lines, **kw: lines[0]["spans"][0]["text"])
    monkeypatch.setattr(dl, "text_to_text", lambda lines, **kw: lines[0]["spans"][0]["text"])

    def page(number, kind):
        lines = [{"spans": [{"text": "Edition 5"}]}]
        box = dl.LayoutBox(8, 970, 325, 982, kind, textlines=lines)
        return dl.PageLayout(number, 700, 1000, [box])

    middle = page(2, "text")
    pages = [page(1, "page-footer"), middle, page(3, "page-footer")]
    doc = dl.ParsedDocument(pages=pages, page_count=3, metadata={}, toc=[])
    for render in (doc.to_markdown, doc.to_text):
        assert render(footer=False) == ""
        assert render(footer=True).count("Edition 5") == 3
        chunk = render(footer=False, page_chunks=True)[1]
        assert chunk["page_boxes"][0]["pos"] == (0, 0)
        assert middle.boxes[0].boxclass == "text"

    middle.boxes[0].x0 += 1
    assert doc.to_markdown(footer=False) == "Edition 5"
    middle.boxes[0].x0 -= 1
    middle.boxes[0].textlines[0]["spans"][0]["text"] = "Body"
    assert doc.to_text(footer=False) == "Body"
    doc.pages = pages[:2]
    middle.boxes[0].textlines[0]["spans"][0]["text"] = "Edition 5"
    assert doc.to_text(footer=False) == "Edition 5"


def test_370():
    # https://github.com/ArtifexSoftware/sce/issues/137
    print()
    path = os.path.normpath(f'{__file__}/../../tests/test_370.pdf')
    path_expected = os.path.normpath(f'{__file__}/../../tests/test_370_expected.md')
    path_actual = os.path.normpath(f'{__file__}/../../tests/test_370_actual.md')
    
    with open(path_expected, encoding='utf8') as f:
        expected = f.read()
    
    with pymupdf.open(path) as document:
        print('test_370(): calling pymupdf4llm.to_markdown().')
        actual = pymupdf4llm.to_markdown(
                document,
                write_images=False,  # do not write image files
                embed_images=False,  # embed images as base64 strings
                image_format="jpg",  # image format (embedded or written)
                header=False,  # include/omit page headers
                footer=False,  # include/omit page footers
                show_progress=True,
                force_text=True,
                page_separators=True,
                )
    with open(path_actual, 'w', encoding='utf8') as f:
        f.write(actual)

    if getattr(pymupdf, "_layout_enabled", False) and hasattr(pymupdf.layout, "page_table_data"):
        _check_vigraph(expected, actual)
        return

    lines = difflib.unified_diff(
            expected.split('\n'),
            actual.split('\n'),
            lineterm='',
            )
    
    for line in lines:
        print(f'test_370():    {line.encode()}', flush=1)
    
    print(f'test_370(): {actual==expected=}', flush=1)
    assert actual == expected
