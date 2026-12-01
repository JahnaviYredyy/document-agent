
from pathlib import Path

from pypdf import PdfReader


class PDFReader:

    def read(self, file_path: Path) -> dict:
        """Extract text and image information from a PDF."""

        reader = PdfReader(file_path)

        # Check whether the PDF is encrypted.
        if reader.is_encrypted:
            raise ValueError(
                f"PDF is encrypted and cannot be read: {file_path.name}"
            )

        pages = []
        empty_pages = []

        for page_number, page in enumerate(reader.pages, start=1):

            # Extract text from the current page.
            extracted_text = (page.extract_text() or "").strip()

            # Detect images present on this page.
            image_count = len(page.images)

            has_text = bool(extracted_text)
            has_images = image_count > 0

            pages.append({
                "page_number": page_number,
                "text": extracted_text,
                "has_text": has_text,
                "has_images": has_images,
                "image_count": image_count
            })

            if not has_text:
                empty_pages.append(page_number)

        return {
            "page_count": len(reader.pages),
            "pages": pages,
            "empty_pages": empty_pages
        }
