This is an empty package that is required by pymupdf-2.x, in order to avoid
a pip bug that can result in a broken installation when upgrading from
pymupdf-1.x to pymupdf-2.x.

[The pymupdf-2.x package now contains the 4llm code that used to be in
pymupdf4llm-1.x.]

To install pymupdf please do `pip install pymupdf`.

Installing full PyMuPDF 2.4 automatically installs MuRuntime and MuOCR.
With Layout enabled, ViGraph identifies pages that need OCR and
`pymupdf4llm.to_markdown("scan.pdf")` uses MuOCR to read them.
Use `use_ocr=False` to disable it or pass a custom `ocr_function`.
Automatic and forced layout OCR and batch conversion work without
ONNX Runtime or OpenCV on the native build.

To review the 2.4 changes, check out the matching PyMuPDF, pymupdf_layout
and pymupdf4llm PRs in sibling directories. Follow `REVIEW.md` in
pymupdf_layout and run `python -m wheel_tools.review` there with CPython
3.11. This tests the installed 4LLM code, including Markdown and HTML
tables, scanned pages, custom OCR and batch conversion.

For the original ONNX classifier in `pymupdf4llm.helpers.utils.analyze_page`,
run `python -m pip install "pymupdf[ort]"` or `python -m pip install "pymupdf4llm[ort]"`.
The model is bundled. Its runtime loads only when classification is needed.
Use `analyze_page(page, classify=False)` for statistics alone.

To exercise the optional RapidOCR integration, install RapidOCR 3.x with
its dependencies in a separate test environment and set
`PYMUPDF4LLM_TEST_RAPIDOCR_DOWNLOAD=1` before running the language tests.
The opt-in test downloads the Korean recognition model.

The built-in reader always uses its bundled dictionary. Setting
`ocr_language` leaves that dictionary unchanged. When the reader runs
with a non-default language, the parser reports this once per document.
For language selection, supply an OCR callback. It receives the original
`ocr_language` string as `language`. For example, with English and Korean
Tesseract data installed, use

```python
import pymupdf4llm
from pymupdf4llm.ocr import tesseract_api

text = pymupdf4llm.to_markdown(
    "scan.pdf", ocr_function=tesseract_api.exec_ocr, ocr_language="eng+kor"
)
```

Currently the command `pip install pymupdf4llm` will also install pymupdf,
but this is deprecated and will be disabled at some point in the future.
