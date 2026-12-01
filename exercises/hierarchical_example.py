class Document:
    def __init__(self,name,status):
        self.name=name
        self.status=status
    def display(self):
        print(f"Name:{self.name}")
        print(f"Status:{self.status}")

class PDFDocument(Document):
    def display_pdf_info(self):
        print("PDF Information")
class CSVDocument(Document):
    def display_csv_info(self):
        print("CSV Information")
class MarkdownDocument(Document):
    def display_markdown_info(self):
        print("Markdown Information")

pdf=PDFDocument("policy.pdf","Imported")
csv=CSVDocument("students.csv","Failed")
md=MarkdownDocument("text.md","Deleted")

pdf.display()
pdf.display_pdf_info()
print()

csv.display()
csv.display_csv_info()
print()

md.display()
md.display_markdown_info()
print()
