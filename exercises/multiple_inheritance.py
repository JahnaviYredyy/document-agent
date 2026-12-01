class Document:
    def __init__(self,name):
        self.name=name
    def show_name(self):
        print("Document Name:",self.name)

class Printable:
    def print_document(self):
        print("Printing Documents..")

class Shareable:
    def share_document(self):
        print("Sharing document..")
    
class PDFDocument(Document,Printable,Shareable):
    pass 

pdf=PDFDocument("report.pdf")
pdf.show_name()
pdf.print_document()
pdf.share_document()



