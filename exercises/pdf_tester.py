from pathlib import Path
from document_agent.documents.pdf_reader import PDFReader

pdf_path = Path("data/storage/b0a8e0494b1248d2428dfe757ee25db86ad8b05ae3131d856ab51afab797fa37_Sample all.pdf")

reader = PDFReader()

result = reader.read(pdf_path)

print("Total pages:", result["page_count"])
print("Empty pages:", result["empty_pages"])

for page in result["pages"]:
    print("\nPage:", page["page_number"])
    print("Text:", page["text"][:200])
    print("Images:", page["image_count"])