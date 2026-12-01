class Document:
    application="Document Manager"
    supported_formats=[]

    def __init__(self,name,status):
        self.name=name
        self.status=status
doc1=Document("Company_policy.txt","Imported")
doc2=Document("meeting_notes.md","Processing")

print(doc1.application)
print(doc2.application)

print(doc1.name,doc1.status)
print(doc2.name,doc2.status)

doc1.status= "Completed"
print(doc1.status)
print(doc2.status)

doc1.supported_formats.append("PDF")
print(doc2.supported_formats)
print(Document.supported_formats)

doc1.application="Personal manager"

print(doc1.application)
print(doc2.application)
print(Document.application)
