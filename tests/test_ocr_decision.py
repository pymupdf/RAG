"""Keep the optional original classifier independent of the Layout OCR path."""

from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path

import pymupdf
import pytest

from pymupdf4llm.helpers.utils import analyze_page
from pymupdf4llm.ocr.analyze_page import _MODEL_PATH, OCR_MODEL_THRESHOLD


def test_original_model():
    assert sha256(_MODEL_PATH.read_bytes()).hexdigest() == (
        "f72d8975dfc650d6761f793dad424939e70bb94a27d13de8d3507033c74fa101"
    )
    assert not _MODEL_PATH.with_suffix(".mupack").exists()


def test_scan_and_text():
    with pymupdf.open() as src, pymupdf.open() as pdf:
        text = src.new_page(width=500, height=200)
        text.insert_text((35, 60), "DOCUMENT NUMBER", fontsize=26)
        text.insert_text((35, 130), "TOTAL 12345", fontsize=26)
        assert not analyze_page(text)["needs_ocr"]
        scan = pdf.new_page(width=500, height=650)
        scan.insert_image(text.rect, pixmap=text.get_pixmap(matrix=pymupdf.Matrix(2, 2)))
        assert analyze_page(scan, classify=False)["img_area"] > 0
        if find_spec("onnxruntime") is None:
            with pytest.raises(ModuleNotFoundError) as exc:
                analyze_page(scan)
            assert exc.value.name == "onnxruntime"
            return
        result = analyze_page(scan)
        assert result["probability"] == pytest.approx(0.9936102032661438, abs=1e-6)
        assert result["needs_ocr"] == (result["probability"] >= OCR_MODEL_THRESHOLD)
