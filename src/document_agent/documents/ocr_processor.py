
from pathlib import Path

from pdf2image import convert_from_path

from document_agent.libraries.tesseract_engine import TesseractEngine


class OCRProcessor:
    """
    Coordinates OCR processing using the selected OCR engine.

    Supported engines:
    - Tesseract
    - RapidOCR

    Only the selected engine is initialized.
    """

    def __init__(
        self,
        language: str = "eng",
        dpi: int = 300,
        oem: int = 1,
        psm: int = 3,
        engine: str = "tesseract",
    ):
        self.language = language
        self.dpi = dpi
        self.oem = oem
        self.psm = psm

        self.selected_engine = engine.lower().strip()

        self.confidence_threshold = 60
        self.max_dpi = 400

        self.ocr_engine = self._initialize_engine()

    def _initialize_engine(self):
        """Initialize only the selected OCR engine."""

        if self.selected_engine == "tesseract":

            return TesseractEngine(
                language=self.language,
                dpi=self.dpi,
                oem=self.oem,
                psm=self.psm,
            )

        elif self.selected_engine == "rapidocr":

            from document_agent.libraries.rapidocr_engine import (
                RapidOCREngine,
            )

            return RapidOCREngine(
                language=self.language
            )

        elif self.selected_engine == "easyocr":

            raise NotImplementedError(
                "EasyOCR integration has not been implemented yet."
            )

        else:
            raise ValueError(
                f"Unsupported OCR engine: {self.selected_engine}"
            )

    def get_ocr_config(self) -> dict:
        """Return the selected OCR configuration."""

        return {
            "engine": self.selected_engine,
            "language": self.language,
            "dpi": self.dpi,
            "oem": self.oem,
            "psm": self.psm,
        }

    def process_image(self, image) -> dict:
        """Run OCR using the selected OCR engine."""

        result = self.ocr_engine.process_image(image)

        return {
            "text": result.get("text", ""),
            "confidence": result.get("confidence"),
            "psm": result.get("psm"),
            "engine": self.selected_engine,
        }

    def process_page(
        self,
        file_path: Path,
        page_number: int,
        page,
    ) -> dict:
        """
        Render a complete PDF page and perform OCR.

        Tesseract uses its existing adaptive DPI implementation.
        RapidOCR uses adaptive DPI retry.
        """

        # Preserve the existing Tesseract implementation.
        if self.selected_engine == "tesseract":

            result = self.ocr_engine.process_page(
                file_path,
                page_number,
                page,
            )

            result["engine"] = self.selected_engine
            return result

        # RapidOCR page processing.
        selected_dpi = self._select_dpi(page)

        images = convert_from_path(
            file_path,
            first_page=page_number,
            last_page=page_number,
            dpi=selected_dpi,
        )

        if not images:
            return {
                "text": "",
                "confidence": None,
                "psm": None,
                "dpi": selected_dpi,
                "engine": self.selected_engine,
            }

        best_result = self.process_image(images[0])

        best_confidence = best_result["confidence"] or 0.0

        # Retry at higher DPI when confidence is low.
        if (
            best_confidence < self.confidence_threshold
            and selected_dpi < self.max_dpi
        ):

            retry_dpi = self.max_dpi

            retry_images = convert_from_path(
                file_path,
                first_page=page_number,
                last_page=page_number,
                dpi=retry_dpi,
            )

            if retry_images:

                retry_result = self.process_image(
                    retry_images[0]
                )

                retry_confidence = (
                    retry_result["confidence"] or 0.0
                )

                if retry_confidence > best_confidence:
                    best_result = retry_result
                    selected_dpi = retry_dpi

        return {
            "text": best_result["text"],
            "confidence": best_result["confidence"],
            "psm": None,
            "dpi": selected_dpi,
            "engine": self.selected_engine,
        }

    def _select_dpi(self, page) -> int:
        """Select rendering DPI based on PDF page dimensions."""

        page_width = float(page.mediabox.width)
        page_height = float(page.mediabox.height)

        width_inches = page_width / 72
        height_inches = page_height / 72

        if width_inches < 5.5 or height_inches < 5.5:
            return 400

        return self.dpi
