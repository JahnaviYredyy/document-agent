
from pathlib import Path

import numpy as np
from PIL import Image
from rapidocr import RapidOCR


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

        extracted_text = []
        confidences = []

        for text, score in zip(texts, scores):
            if text and text.strip():
                extracted_text.append(text.strip())
                confidences.append(float(score) * 100)

        average_confidence = (
            sum(confidences) / len(confidences)
            if confidences
            else None
        )

        return {
            "text": " ".join(extracted_text),
            "confidence": average_confidence,
            "engine": "rapidocr",
            "psm": None,
        }
