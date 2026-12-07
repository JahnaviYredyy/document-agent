from pathlib import Path
import pytesseract
from pdf2image import convert_from_path

pdf_path = Path("data/storage/b0a8e0494b1248d2428dfe757ee25db86ad8b05ae3131d856ab51afab797fa37_Sample all.pdf")
images = convert_from_path(pdf_path)
for page_number, image in enumerate(images,start = 1):
    extracted_text = pytesseract.image_to_string(
        image,
        lang="eng",
    )
    print(f"\nPage {page_number}")
    print("---------------------")

    if extracted_text.strip():
        print(extracted_text)
    else:
        print("No text recognized in this image")
