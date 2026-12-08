import pytesseract
from pathlib import Path
from pypdf import PdfReader
from pdf2image import convert_from_path


class PDFReader:

    def read(self, file_path: Path) -> dict:
        """Extract text and image information from a PDF."""

        reader = PdfReader(file_path)

        # Check whether the PDF is encrypted.
        if reader.is_encrypted:
            raise ValueError(f"PDF is encrypted and cannot be read: {file_path.name}")
            
        pages = []
        empty_pages = []

        for page_number, page in enumerate(reader.pages, start=1):

            # Extract text from the current page.
            extracted_text = (page.extract_text() or "").strip()

            # Detect images present on this page.
            image_count = len(page.images)

            has_text = bool(extracted_text)
            has_images = image_count > 0

            text_source = "pdf" if has_text else None

            if not has_text:
                images = convert_from_path(
                    file_path,
                    first_page=page_number,
                    last_page=page_number,
                    dpi=200,
                )

                if images:
                    ocr_text = pytesseract.image_to_string(
                        images[0],
                        lang="eng",
                    ).strip()

                    if ocr_text:
                        extracted_text = ocr_text
                        has_text = True
                        text_source = "ocr"

            pages.append({
                "page_number": page_number,
                "text": extracted_text,
                "text_source": text_source,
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
