
import pytesseract

from pathlib import Path
from pdf2image import convert_from_path

from document_agent.documents.ocr_config_selector import OCRConfigSelector


class OCRProcessor:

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

        self.config_selector = OCRConfigSelector()

        self.confidence_threshold = 60
        self.max_dpi = 400

    def get_ocr_config(self) -> dict:
        """Returns the default OCR configuration."""

        return {
            "language": self.language,
            "dpi": self.dpi,
            "oem": self.oem,
            "psm": self.psm,
        }

    def calculate_confidence(self, ocr_data: dict) -> float:
        """Calculates average confidence from recognised words."""

        confidences = [
            float(conf)
            for word, conf in zip(
                ocr_data["text"],
                ocr_data["conf"]
            )
            if word.strip() and float(conf) >= 0
        ]

        if not confidences:
            return 0

        return sum(confidences) / len(confidences)

    def extract_ocr_text(self, ocr_data: dict) -> str:
        """Extracts recognised words from OCR data."""

        words = [
            word.strip()
            for word in ocr_data["text"]
            if word.strip()
        ]

        return " ".join(words)

    def perform_ocr(self, image, psm: int) -> dict:
        """Performs OCR on an image."""

        ocr_data = pytesseract.image_to_data(
            image,
            lang=self.language,
            config=f"--oem {self.oem} --psm {psm}",
            output_type=pytesseract.Output.DICT
        )

        return {
            "text": self.extract_ocr_text(ocr_data),
            "confidence": self.calculate_confidence(ocr_data),
            "psm": psm
        }

    def process_image(self, image) -> dict:
        """
        Performs adaptive OCR on an extracted image region.
        """

        # Step 1: Select OCR configuration.
        ocr_config = self.config_selector.select_config(image)

        initial_psm = ocr_config["psm"]

        # Step 2: First OCR attempt.
        best_result = self.perform_ocr(
            image,
            initial_psm
        )

        # Step 3: Retry using alternate PSM.
        if best_result["confidence"] < self.confidence_threshold:

            retry_psm = 6 if initial_psm != 6 else 3

            retry_result = self.perform_ocr(
                image,
                retry_psm
            )

            if retry_result["confidence"] > best_result["confidence"]:
                best_result = retry_result

        # Step 4: Return the best result.
        return {
            "text": best_result["text"],
            "confidence": best_result["confidence"],
            "psm": best_result["psm"]
        }

    def process_page(
        self,
        file_path: Path,
        page_number: int,
        page
    ) -> dict:
        """
        Renders a complete PDF page and performs adaptive OCR.
        Used for scanned pages.
        """

        # Step 1: Select initial DPI.
        selected_dpi = self.config_selector.select_dpi(page)

        # Step 2: Render the PDF page.
        images = convert_from_path(
            file_path,
            first_page=page_number,
            last_page=page_number,
            dpi=selected_dpi,
        )

        if not images:
            return {
                "text": "",
                "confidence": 0,
                "psm": None,
                "dpi": selected_dpi
            }

        page_image = images[0]

        # Step 3: Perform OCR.
        best_result = self.process_image(page_image)

        # Step 4: Retry at higher DPI if confidence is low.
        if (
            best_result["confidence"] < self.confidence_threshold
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

                if (
                    retry_result["confidence"]
                    > best_result["confidence"]
                ):
                    best_result = retry_result
                    selected_dpi = retry_dpi

        # Step 5: Return the best OCR result.
        return {
            "text": best_result["text"],
            "confidence": best_result["confidence"],
            "psm": best_result["psm"],
            "dpi": selected_dpi
        }
