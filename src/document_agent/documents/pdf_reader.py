import pytesseract
from pathlib import Path
from pypdf import PdfReader
from pdf2image import convert_from_path
from document_agent.documents.ocr_config_selector import OCRConfigSelector

class PDFReader:

    def __init__(
        self,
        language:str = "eng",
        dpi: int = 300,
        oem: int = 1,
        psm:int =3
    ):
        self.language = language
        self.dpi = dpi
        self.oem = oem
        self.psm = psm

        self.config_selector = OCRConfigSelector()

    def get_ocr_config(self)->dict:
        """Returns the current ocr configuration"""

        return{
            "language":self.language,
            "dpi":self.dpi,
            "oem":self.oem,
            "psm":self.psm,
        }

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
            average_confidence = None
            selected_psm = None

            if not has_text:
                images = convert_from_path(
                    file_path,
                    first_page=page_number,
                    last_page=page_number,
                    dpi=self.dpi,
                )

                if images:
                    page_image = images[0]

                ocr_config=self.config_selector.select_config(page_image)
                ocr_config["language"]=self.language
                ocr_config["oem"]=self.oem
                ocr_config["dpi"]=self.dpi

                selected_psm = ocr_config["psm"]

                ocr_data=pytesseract.image_to_data(
                    page_image,
                    lang=ocr_config["language"],
                    config=(
                        f" --oem{ocr_config['oem']}"
                        f" --psm{selected_psm}"
                    ),
                    output_type=pytesseract.Output.DICT
                )

                recognised_words=[
                    word.strip()
                    for word in ocr_data["text"]
                    if word.strip()
                ]

                ocr_text=" ".join(recognised_words)

                confidences=[
                    float(conf)
                    for word, conf in zip(
                        ocr_data["text"],
                        ocr_data["conf"]
                    )
                    if word.strip() and float(conf)>=0
                ]

                average_confidence = (
                    sum(confidence)/len(confidence)
                    if confidence else 0
                )

                if average_confidence< 60:
                    retry_psm = 6 if selected_psm != 6 else 3
                    retry_text = pytesseract.image_to_string(
                        page_image,
                        lang=self.language,
                        config=(
                            f"--oem{self.oem}"
                            f"--psm{retry.psm}"
                        )
                    ).strip()

                    if retry_text:
                        ocr_text = retry_text
                        selected_psm = retry_psm
                    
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
                "image_count": image_count,
                "ocr_confidence":average_confidence,
                "selected_psm":selected_psm
            })

            if not has_text:
                empty_pages.append(page_number)

        return {
            "page_count": len(reader.pages),
            "pages": pages,
            "empty_pages": empty_pages
        }
