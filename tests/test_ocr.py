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


def test_ocr_1():
    from pymupdf4llm.helpers.document_layout import select_ocr_function

    if pymupdf.mupdf_version_tuple < (1, 28):
        print(f'test_ocr_1(): not running because {pymupdf.mupdf_version=} < 1.28.')
        return
    print()
    path = os.path.normpath(f'{g_root}//tests/test_ocr_loremipsum_FFFD.pdf')
    md = pymupdf4llm.to_markdown(path)
    with open(f'{g_root}/tests/out_test_ocr_1.md', 'w', encoding='utf-8') as f:
        f.write(md)
    reader = select_ocr_function()
    if reader is not None:
        assert md.strip()
        assert REPLACEMENT_UNICODE not in md
        if pymupdf._layout_enabled and reader is getattr(pymupdf.layout, "ocr_page", None):
            assert "brute" in md.lower()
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
