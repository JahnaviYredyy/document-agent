from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Integer

class Base(DeclarativeBase):
    pass 
class Employee(Base):
    __tablename__="employees"

    id:Mapped[int] = mapped_column(primary_key=true)
    name:Mapped[string]=mapped_column(String(100))
    department:Mapped[string]=mapped_column(string(100))
    salary:Mapped[int]=mapped_column(Integer)

