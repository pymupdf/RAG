import math
import os

import numpy as np
import pymupdf
from pymupdf import mupdf

# maximum pixel count for OCR, default 10 millions
MAX_PIXELS = int(os.getenv("PYMUPDF_MAX_OCRSIZE", 10)) * 10**6


def max_dpi_for_page(mediabox, max_pixels: int = 0) -> int:
    """
    Compute the maximum integer DPI such that
    page.get_pixmap(dpi=dpi) has < max_pixels pixels.
    """
    w_pt = mediabox[2] - mediabox[0]
    h_pt = mediabox[3] - mediabox[1]

    if w_pt <= 0 or h_pt <= 0:
        return 0

    # a = width_in_inches, b = height_in_inches
    a = w_pt / 72
    b = h_pt / 72

    dpi_est = math.sqrt(max_pixels / (a * b))
    return int(dpi_est)


def pixmap_is_empty(pix, threshold=250):
    # Only a uniform, near-white page is empty. Avoid building a histogram
    # for every scan or photograph when a single dark sample rules it out.
    samples = np.frombuffer(pix.samples_mv, dtype=np.uint8)
    return not samples.size or (int(samples.min()) >= threshold and pix.color_count() == 1)


def get_pixmap(displaylist, dpi=150, rects=None, empty_threshold=250):
    """Make a pixmap from the page ignoring text in the rects."""
    mediabox = displaylist.rect
    # An empty list means there is no legible text to mask. In particular,
    # keep the glyphs visible when every span has a broken Unicode mapping.
    if rects is None:
        rects = [mediabox]
    max_dpi = max_dpi_for_page(mediabox, max_pixels=MAX_PIXELS)
    if dpi > max_dpi:
        pymupdf.message(
            f"Page too large for {dpi=}, reducing to dpi={max_dpi}. Results may be impaired."
        )
        dpi = max_dpi

    # Matrix for desired DPI
    ctm = mupdf.fz_make_matrix(dpi / 72, 0, 0, dpi / 72, 0, 0)

    # Returns a RGB fz_pixmap
    pm = mupdf.fz_new_pixmap_from_display_list_culling_text2(
        displaylist,
        ctm,
        mupdf.fz_device_rgb(),
        0,
        [mupdf.ll_fz_make_rect(*r) for r in rects],
    )

    # Convert to a PyMuPDF pixmap
    pix = pymupdf.Pixmap(pm, 0)
    pix.set_dpi(dpi, dpi)
    empty = pixmap_is_empty(pix, threshold=empty_threshold)
    return pix, empty
