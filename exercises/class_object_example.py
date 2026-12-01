class Document:
    def __init__(self,name,file_type,status):
        self.name=name
        self.file_type=file_type
        self.status="Imported"
    def display_details(self):
        print("Document Name:",self.name)
        print("File type:",self.file_type)
        print("Status:",self.status)
doc3=Document("meeting_notes.md","md","Imported")
doc3.display_details()