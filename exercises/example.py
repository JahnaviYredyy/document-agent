def calculate _size(size,unit="bytes"):
    return f"{size}{unit}"

print(calculate_size(1024))
print(calculate_size(5,"MB"))

def list_documents(*filenames):
    for filename in filenames:
        print(filename)

list_documents("policy.pdf","employees.csv","notes.txt")

def show_metadata(**metadata):
    for key,value in metadata.items():
        print(f"{key}:{value}")

show_metadata(name="report.pdf",status="Imported",size=2048)

def document_summary(name,*tags,**details):
    print(f"Document name:{name}")
    print("Tags:")
    for tag in tags:
        print(f"-{tag}")
    print("Details:")
    for key,value in details.items():
        print(f"{key}:{value}")

document_summary(
    "company_policy.pdf",
    "company",
    "policy",
    "important",
    status="Imported"
    size=4096,
    file_type=".pdf"
)
