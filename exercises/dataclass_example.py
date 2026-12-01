from dataclasses import dataclass, field 

@dataclass
class document:
    name: str
    file_type: str
    status: str ="Imported"
    tags: list = field(default_factory=list)

    def display(self):
        print("Name:", self.name)
        print("Type:", self.file_type)
        print("Status:", self.status)
        print("Tags:", self.tags)

d1 = Document("company_policy.txt","Txt")
d2 = Document("employees.csv","Csv")

d1.tags.append("Important")
d1.display()
print("-------------")
d2.display()
print("Are documents equal?",d1==d2)