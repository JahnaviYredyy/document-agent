class Document:
    VALID_STATUSES = {
        "Imported",
        "Processing",
        "Completed",
        "Failed"
    }
    def __init(self,name,status):
        self.name=name
        self.status=status

    @property
    def status(self):
        return self._status 
    @status.setter 
    def status(self,value):
        if value not in self.VALID_STATUSES:
            raise ValueError(
                f"Invalid status:{value}"
            )
        self._status=value

    def display(self):
        print("Name:",self.name)
        print("Status:",self.status)

d1 = Document("Compnay_policy.txt","Imported")
d1.display()
d1.status="Completed"
d1.display()
