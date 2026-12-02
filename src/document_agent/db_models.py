from sqlalchemy import(BigInteger,DateTime,Integer,String,Text)
from sqlalchemy.orm import DeclarativeBase,Mapped,mapped_column

class Base(DeclarativeBase):
    """Base class for all declarative models"""
    pass
 
class DocumentModel(Base):
    """Represents a document in the postgres sql database"""

    __tablename__="documents"

    id:Mapped[str]=mapped_column(String(40),primary_key=True,)
    original_name:Mapped[str]=mapped_column(Text,nullable=False,)
    file_type:Mapped[str]=mapped_column(String(50),nullable=False,)
    sha256:Mapped[str]=mapped_column(String(64),unique=True,nullable=False,)
    size_bytes:Mapped[int]=mapped_column(BigInteger,nullable=False,)
    stored_path:Mapped[str]=mapped_column(Text,nullable=False,)
    status:Mapped[str]=mapped_column(String(50),nullable=False,)
    imported_at:Mapped[object]=mapped_column(DateTime(timezone=True),nullable=False,)
    page_count:Mapped[int | None]=mapped_column(Integer,nullable=True,)