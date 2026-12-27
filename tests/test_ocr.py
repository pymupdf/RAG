import os

import pymupdf
import pymupdf4llm


REPLACEMENT_UNICODE = chr(0xFFFD)
g_root = os.path.normpath(f'{__file__}/../..')

def _ocr_tesseract_available():
    try:
        tesseract = pymupdf.get_tessdata() 
    except Exception:
        tesseract = None
    return bool(tesseract)


def _ocr_rapidocr_onnxruntime_available():
    try:
        import rapidocr_onnxruntime
    except Exception:
        rapidocr_onnxruntime = None
    return bool(rapidocr_onnxruntime)


def test_ocr_1():
    if pymupdf.mupdf_version_tuple < (1, 28):
        print(f'test_ocr_1(): not running because {pymupdf.mupdf_version=} < 1.28.')
        return
    print()
    path = os.path.normpath(f'{g_root}//tests/test_ocr_loremipsum_FFFD.pdf')
    md = pymupdf4llm.to_markdown(path)
    with open(f'{g_root}/tests/out_test_ocr_1.md', 'w', encoding='utf-8') as f:
        f.write(md)
    if _ocr_tesseract_available() or _ocr_rapidocr_onnxruntime_available():
        assert REPLACEMENT_UNICODE not in md
    else:
        assert REPLACEMENT_UNICODE in md

def test_ocr_2():
    print()
    path = os.path.normpath(f'{g_root}/tests/test_ocr_loremipsum_FFFD.pdf')
    md = pymupdf4llm.to_markdown(path, use_ocr=False)
    with open(f'{g_root}/tests/out_test_ocr_2.md', 'w', encoding='utf-8') as f:
        f.write(md)
    assert REPLACEMENT_UNICODE in md

def test_ocr_3():
    if pymupdf.mupdf_version_tuple < (1, 28):
        print(f'test_ocr_3(): not running because {pymupdf.mupdf_version=} < 1.28.')
        return
    print()
    path = os.path.normpath(f'{g_root}/tests/test_ocr_loremipsum_svg.pdf')
    md = pymupdf4llm.to_markdown(path)
    md_no_ocr = pymupdf4llm.to_markdown(path, use_ocr=False)
    with open(f'{g_root}/tests/out_test_ocr_3.md', 'w') as f:
        f.write(md)
    with open(f'{g_root}/tests/out_test_ocr_3_no_ocr.md', 'w', encoding='utf-8') as f:
        f.write(md_no_ocr)
    if _ocr_tesseract_available():
        assert len(md_no_ocr) < len(md)
    else:
        md_no_ocr == md


def test_only_replaced_ocr_placeholders_are_omitted():
    from pymupdf4llm.helpers.document_layout import _drop_recovered_placeholders

    def span(text, left, right, font="Arial"):
        return dict(text=text, bbox=(left, 0, right, 10), font=font)

    bad = span(REPLACEMENT_UNICODE * 12, 0, 100)
    first = span("hello", 0, 42, "GlyphLessFont")
    second = span("world", 55, 100, "GlyphLessFont")
    other = span(REPLACEMENT_UNICODE * 3, 110, 135)
    mixed = span("A" + REPLACEMENT_UNICODE, 0, 100)
    line = [bad, first, mixed, second, other]
    assert _drop_recovered_placeholders(line) == [first, mixed, second, other]
    assert line[0] == bad

    # Neither duplicate OCR words nor unrelated native text suffice.
    for words in ([], [first, first], [span("hello", 0, 100)]):
        assert _drop_recovered_placeholders([bad, *words]) == [bad, *words]
