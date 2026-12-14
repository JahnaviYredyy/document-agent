#This file identifies images embedded in pdf and determine their positions
import fitz

from pathlib import Path
from PIL import Image


class PDFImageExtractor:
    """Identifies embedded image regions in PDF pages and renders those regions as PIL images."""

    def extract_images(
        self,
        file_path: Path,
        page_number: int,
        dpi: int = 300
    ) -> list[dict]:

        extracted_images = []

        # Open the PDF.
        document = fitz.open(file_path)

        try:
            # PDF page numbers are zero-based in PyMuPDF.
            page = document[page_number - 1]

            # Find images and their positions on the page.
            image_info = page.get_image_info(xrefs=True)

            seen_regions = set()

            for info in image_info:

                # Gets and converts coordinates into rectangle
                bbox = fitz.Rect(info["bbox"])

                # Keep the region inside the page boundaries.
                bbox = bbox & page.rect

                if bbox.is_empty or bbox.is_infinite:
                    continue

                # Avoid processing identical image regions twice.
                region_key = tuple(
                    round(value, 2)
                    for value in bbox
                )

                if region_key in seen_regions:
                    continue

                seen_regions.add(region_key)

                # Render only this image region.
                pixmap = page.get_pixmap(
                    dpi=dpi,
                    clip=bbox,
                    alpha=False      #produces an image without a transparent background
                )

                # Convert rendered region into a PIL image.
                image = Image.frombytes(
                    "RGB",
                    [pixmap.width, pixmap.height],
                    pixmap.samples
                )

                extracted_images.append({
                    "image": image,
                    "bbox": tuple(bbox),
                    "width": info["width"],
                    "height": info["height"],
                    "xref": info["xref"]
                })

        finally:
            document.close()

        return extracted_images
