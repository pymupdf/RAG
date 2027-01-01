# Testing PyMuPDF4LLM

Run `python -m pytest tests` with a full PyMuPDF build containing the
matching Layout and PyMuPDF4LLM sources. The bundled OCR tests use MuOCR
and do not download models.

To exercise the optional RapidOCR integration, install RapidOCR 3.x with
its dependencies in a separate test environment and set
`PYMUPDF4LLM_TEST_RAPIDOCR_DOWNLOAD=1` before running the language tests.
The opt-in test downloads the Korean recognition model.
