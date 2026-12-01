class Document:
    def __init__(self,name,status):
        self.name=name
        self.status=status
    def show_name(self):
        print("Document Name:" +self.name)
class CSVDocument(Document):
    def show_format(self):
        print("File format:CSV")
csv_doc=CSVDocument("employees.csv","Imported")
csv_doc.show_name()
csv_doc.show_format()
print(csv_doc.status)