class PDFReader:
    def read(self):
        print("Reading PDF file")
class CSVReader:
    def read(self):
        print("Reading CSV file")
class TextReader:
    def read(self):
        print("Reading text file")

def read_document(reader):
    reader.read()

pdf=PDFReader()
csv=CSVReader()
txt=TextReader()

read_document(pdf)
read_document(csv)
read_document(txt)

