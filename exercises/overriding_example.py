class Document:
    def __init__(self,name):
        self.name=name
    def show_name(self):
        print("Document Name:",self.name)

class CSVDocument(Document):
    def show_format(self):
        print("Format:CSV")

class ExcelCSVDocument(CSVDocument):
    def show_source(self):
        print("Source: Excel export")

doc=ExcelCSVDocument("monthly_report.csv")
doc.show_name()
doc.show_format()
doc.show_source()



