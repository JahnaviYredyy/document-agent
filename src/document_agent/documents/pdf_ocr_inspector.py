"""Lightweight PDF inspection to decide whether OCR options are needed."""

from pathlib import Path

import pymupdf


def inspect_pdf_bytes_for_ocr(file_bytes: bytes, filename: str) -> dict:
    """Inspect a PDF in memory for embedded images or scanned (textless) pages."""
    image_pages: list[int] = []
    scanned_pages: list[int] = []

    document = pymupdf.open(stream=file_bytes, filetype="pdf")
    try:
        if document.is_encrypted:
            return {
                "filename": filename,
                "page_count": 0,
                "needs_ocr": False,
                "image_pages": [],
                "scanned_pages": [],
                "encrypted": True,
            }

        page_count = len(document)
        for index in range(page_count):
            page = document[index]
            page_number = index + 1

            # Check for embedded images inside the visible page bounds.
            has_image = False
            for info in page.get_image_info(xrefs=True):
                bbox = pymupdf.Rect(info["bbox"]) & page.rect
                if not bbox.is_empty and not bbox.is_infinite:
                    has_image = True
                    break

            if has_image:
                image_pages.append(page_number)

            # Check for pages with no selectable text (scanned/image-only).
            if not (page.get_text("text") or "").strip():
                scanned_pages.append(page_number)

        return {
            "filename": filename,
            "page_count": page_count,
            "needs_ocr": bool(image_pages or scanned_pages),
            "image_pages": image_pages,
            "scanned_pages": scanned_pages,
            "encrypted": False,
        }
    finally:
        document.close()


def inspect_file_for_ocr(file_bytes: bytes, filename: str) -> dict:
    """Return OCR inspection info for any supported file."""
    suffix = Path(filename).suffix.lower()
    if suffix != ".pdf":
        return {
            "filename": filename,
            "page_count": None,
            "needs_ocr": False,
            "image_pages": [],
            "scanned_pages": [],
            "encrypted": False,
        }
    return inspect_pdf_bytes_for_ocr(file_bytes=file_bytes, filename=filename)
