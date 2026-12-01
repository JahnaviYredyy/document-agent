class CSVReader:
    def read(self):
        print("Reading CSV file")
    
class DocumentImporter:
    def __init__(self):
        self.reader=CSVReader()
    def import_document(self):
        self.reader.read()
        print("Import Completed")

importer=DocumentImporter()
importer.import_document()

