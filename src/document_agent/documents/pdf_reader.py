
from pathlib import Path
from pypdf import PdfReader

from document_agent.documents.ocr_processor import OCRProcessor
from document_agent.documents.pdf_image_extractor import PDFImageExtractor


class PDFReader:

    def __init__(
        self,
        language: str = "eng",
        dpi: int = 300,
        oem: int = 1,
        psm: int = 3
    ):
        self.language = language
        self.dpi = dpi
        self.oem = oem
        self.psm = psm

        self.ocr_processor = OCRProcessor(
            language=language,
            dpi=dpi,
            oem=oem,
            psm=psm
        )

        self.image_extractor = PDFImageExtractor()

    def get_ocr_config(self) -> dict:
        return self.ocr_processor.get_ocr_config()

    def merge_text(self, pdf_text: str, ocr_text: str) -> str:
        """Combine selectable PDF text and OCR text."""

        if not pdf_text:
            return ocr_text

        if not ocr_text:
            return pdf_text

        # Avoid adding OCR text if the complete OCR result
        # is already present in the PDF text.
        normalize = lambda value: " ".join(value.lower().split())

        if normalize(ocr_text) in normalize(pdf_text):
            return pdf_text

        return pdf_text + "\n" + ocr_text

    def read(self, file_path: Path) -> dict:
        """Extract selectable text and image text from a PDF."""

        reader = PdfReader(file_path)

        if reader.is_encrypted:
            raise ValueError(
                f"PDF is encrypted and cannot be read: {file_path.name}"
            )

        pages = []
        empty_pages = []

        for page_number, page in enumerate(reader.pages, start=1):

            # Step 1: Extract selectable PDF text.
            pdf_text = (page.extract_text() or "").strip()

            extracted_text = pdf_text

            has_text = bool(pdf_text)

            text_source = "pdf" if has_text else None

            average_confidence = None
            selected_psm = None
            selected_dpi = None

            # Step 2: Select DPI for rendering image regions.
            selected_dpi = self.ocr_processor.config_selector.select_dpi(
                page
            )

            # Step 3: Identify and extract image regions.
            image_regions = self.image_extractor.extract_images(
                file_path,
                page_number,
                dpi=selected_dpi
            )

            image_count = len(image_regions)
            has_images = image_count > 0

            ocr_texts = []
            ocr_results = []

            # Step 4: Perform OCR on individual image regions.
            if image_regions:

                for region in image_regions:

                    image = region["image"]

                    ocr_result = self.ocr_processor.process_image(
                        image
                    )

                    if ocr_result["text"]:
                        ocr_texts.append(ocr_result["text"])

                    ocr_results.append(ocr_result)

            # Step 5: Use full-page OCR if no image regions
            # were detected and no selectable text exists.
            elif not has_text:

                ocr_result = self.ocr_processor.process_page(
                    file_path,
                    page_number,
                    page
                )

                if ocr_result["text"]:
                    ocr_texts.append(ocr_result["text"])

                ocr_results.append(ocr_result)

                selected_dpi = ocr_result["dpi"]

            # Step 6: Combine OCR text from all image regions.
            ocr_text = "\n".join(ocr_texts)

            extracted_text = self.merge_text(
                pdf_text,
                ocr_text
            )

            # Step 7: Calculate OCR metadata.
            if ocr_results:

                confidences = [
                    result["confidence"]
                    for result in ocr_results
                ]

                average_confidence = (
                    sum(confidences) / len(confidences)
                )

                # Report the PSM from the highest-confidence region.
                best_result = max(
                    ocr_results,
                    key=lambda result: result["confidence"]
                )

                selected_psm = best_result["psm"]

                # Full-page fallback may have selected a different DPI.
                if not image_regions:
                    selected_dpi = ocr_results[0]["dpi"]

            # Step 8: Determine the text source.
            if ocr_text:
                if pdf_text:
                    text_source = "pdf+ocr"
                else:
                    text_source = "ocr"

            has_text = bool(extracted_text)

            # Step 9: Store page information.
            pages.append({
                "page_number": page_number,
                "text": extracted_text,
                "text_source": text_source,
                "has_text": has_text,
                "has_images": has_images,
                "image_count": image_count,
                "ocr_confidence": average_confidence,
                "selected_psm": selected_psm,
                "selected_dpi": selected_dpi
            })

            if not has_text:
                empty_pages.append(page_number)

        return {
            "page_count": len(reader.pages),
            "pages": pages,
            "empty_pages": empty_pages
        }
