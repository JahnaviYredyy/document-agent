
# This file handles OCR using the Tesseract engine.

from pathlib import Path

import pytesseract
from pdf2image import convert_from_path

from document_agent.documents.ocr_config_selector import OCRConfigSelector
from document_agent.documents.ocr_layout import reconstruct_layout_from_boxes
from document_agent.documents.ocr_table_extractor import (
    reconstruct_text_with_table_grid,
)


class TesseractEngine:
    """Performs OCR using Tesseract."""

    def __init__(
        self,
        language: str = "eng",
        dpi: int = 300,
        oem: int = 1,
        psm: int = 3,
    ):
        self.language = language
        self.dpi = dpi
        self.oem = oem
        self.psm = psm

        self.config_selector = OCRConfigSelector()

        self.confidence_threshold = 60
        self.max_dpi = 400

    def calculate_confidence(self, ocr_data: dict) -> float:
        """Calculate average confidence from recognized words."""

        confidences = [
            float(conf)
            for word, conf in zip(
                ocr_data["text"],
                ocr_data["conf"],
            )
            if word.strip() and float(conf) >= 0
        ]

        if not confidences:
            return 0.0

        return sum(confidences) / len(confidences)

    def extract_ocr_items(self, ocr_data: dict) -> list[dict]:
        """Convert Tesseract OCR dictionary output into bounding-box word items."""
        items = []
        texts = ocr_data.get("text", [])
        lefts = ocr_data.get("left", [])
        tops = ocr_data.get("top", [])
        widths = ocr_data.get("width", [])
        heights = ocr_data.get("height", [])
        confs = ocr_data.get("conf", [])

        for word, left, top, width, height, conf in zip(
            texts, lefts, tops, widths, heights, confs
        ):
            text = (word or "").strip()
            if not text or float(conf) < 0:
                continue
            items.append({
                "text": text,
                "x0": float(left),
                "y0": float(top),
                "x1": float(left) + float(width),
                "y1": float(top) + float(height),
            })

        return items

    def extract_ocr_text(self, ocr_data: dict, image=None) -> str:
        """Reconstruct tables, lines, and label-value pairs from OCR word boxes."""
        items = self.extract_ocr_items(ocr_data)
        if not items:
            return ""
        if image is not None:
            return reconstruct_text_with_table_grid(
                image,
                items,
                preserve_box_boundaries=False,
            )
        return reconstruct_layout_from_boxes(items)

    def perform_ocr(self, image, psm: int) -> dict:
        """Perform OCR on an image."""

        ocr_data = pytesseract.image_to_data(
            image,
            lang=self.language,
            config=f"--oem {self.oem} --psm {psm}",
            output_type=pytesseract.Output.DICT,
        )

        return {
            "text": self.extract_ocr_text(ocr_data, image=image),
            "confidence": self.calculate_confidence(ocr_data),
            "psm": psm,
        }

    def process_image(self, image) -> dict:
        """Perform adaptive OCR on an image region."""

        ocr_config = self.config_selector.select_config(image)

        initial_psm = ocr_config["psm"]

        best_result = self.perform_ocr(
            image,
            initial_psm,
        )

        # Retry using an alternate page segmentation mode.
        if best_result["confidence"] < self.confidence_threshold:

            retry_psm = 6 if initial_psm != 6 else 3

            retry_result = self.perform_ocr(
                image,
                retry_psm,
            )

            if retry_result["confidence"] > best_result["confidence"]:
                best_result = retry_result

        return best_result

    def process_page(
        self,
        file_path: Path,
        page_number: int,
        page,
    ) -> dict:
        """Render and perform OCR on a complete PDF page."""

        selected_dpi = self.config_selector.select_dpi(page)

        images = convert_from_path(
            file_path,
            first_page=page_number,
            last_page=page_number,
            dpi=selected_dpi,
        )

        if not images:
            return {
                "text": "",
                "confidence": 0.0,
                "psm": None,
                "dpi": selected_dpi,
            }

        page_image = images[0]

        best_result = self.process_image(page_image)

        # Retry at higher DPI when confidence is low.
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
                    retry_images[0],
                )

                if (
                    retry_result["confidence"]
                    > best_result["confidence"]
                ):
                    best_result = retry_result
                    selected_dpi = retry_dpi

        return {
            "text": best_result["text"],
            "confidence": best_result["confidence"],
            "psm": best_result["psm"],
            "dpi": selected_dpi,
        }
