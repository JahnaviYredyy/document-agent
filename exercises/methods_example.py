class Document:

    # Class attribute
    application = "Document Manager"
    supported_formats = [".txt", ".md", ".pdf", ".csv"]

    def __init__(self, name, status):
        self.name = name
        self.status = status

    # Instance method
    def display(self):
        print(f"Name: {self.name}")
        print(f"Status: {self.status}")

    # Class method
    @classmethod
    def change_application_name(cls, new_name):
        cls.application = new_name

    # Static method
    @staticmethod
    def is_supported(filename):
        return any(
            filename.endswith(extension)
            for extension in Document.supported_formats
        )


# Create an object
doc1 = Document("policy.pdf", "Imported")

# 1. Instance method
doc1.display()

# 2. Class method
Document.change_application_name("My Document Manager")
print(Document.application)

# 3. Static method
print(Document.is_supported("report.pdf"))
print(Document.is_supported("report.docx"))