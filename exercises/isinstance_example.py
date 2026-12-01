class Document:
    pass


class PDFDocument(Document):
    pass


class CSVDocument(Document):
    pass


class TextDocument(Document):
    pass


pdf = PDFDocument()
csv_doc = CSVDocument()
text_doc = TextDocument()


# True cases
print(isinstance(pdf, PDFDocument))
print(isinstance(pdf, Document))
print(issubclass(CSVDocument, Document))
print(issubclass(TextDocument, Document))


# False cases
print(isinstance(csv_doc, PDFDocument))
print(issubclass(Document, PDFDocument))