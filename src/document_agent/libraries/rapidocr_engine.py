
from pathlib import Path

import numpy as np
from PIL import Image
from rapidocr import RapidOCR

from document_agent.documents.ocr_table_extractor import (
    reconstruct_text_with_table_grid,
)


class RapidOCREngine:
    """OCR engine implementation using RapidOCR with ONNX Runtime."""

    def __init__(self, language="en"):
        self.language = language
        self.ocr = RapidOCR()

    def _prepare_image(self, image):
        """Convert supported image inputs into a supported format."""

        if isinstance(image, (str, Path)):
            return str(image)

        if isinstance(image, Image.Image):
            return image.convert("RGB")

        if isinstance(image, np.ndarray):
            return np.ascontiguousarray(image)

        raise TypeError(
            "RapidOCR expects a PIL image, NumPy array, or image path. "
            f"Received: {type(image).__name__}"
        )

    def process_image(self, image):
        """Extract text and confidence from an image."""

        prepared_image = self._prepare_image(image)

        result = self.ocr(prepared_image)

        texts = result.txts or ()
        scores = result.scores or ()
        boxes = getattr(result, "boxes", None)

        items = []
        extracted_text = []
        confidences = []

        for idx, (text, score) in enumerate(zip(texts, scores)):
            if not text or not text.strip():
                continue
            cleaned = text.strip()
            extracted_text.append(cleaned)
            confidences.append(float(score) * 100)

            if boxes is not None and idx < len(boxes):
                box = boxes[idx]
                xs = [float(pt[0]) for pt in box]
                ys = [float(pt[1]) for pt in box]
                items.append({
                    "text": cleaned,
                    "x0": min(xs),
                    "y0": min(ys),
                    "x1": max(xs),
                    "y1": max(ys),
                })

        average_confidence = (
            sum(confidences) / len(confidences)
            if confidences
            else None
        )

        layout_text = (
            reconstruct_text_with_table_grid(
                prepared_image,
                items,
                preserve_box_boundaries=True,
            )
            if items
            else "\n".join(extracted_text)
        )

        return {
            "text": layout_text,
            "confidence": average_confidence,
            "engine": "rapidocr",
            "psm": None,
        }
