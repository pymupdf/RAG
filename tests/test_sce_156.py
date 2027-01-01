import os

import pymupdf4llm
import pytest


def test_sce_156():
    if not pymupdf4llm._use_layout:
        pytest.skip("OCR requires Layout")
    path = os.path.normpath(f'{__file__}/../../tests/test_sce_156.pdf')
    chunks = pymupdf4llm.to_markdown(path, page_chunks=True, show_progress=False, use_ocr=True)
    assert chunks
