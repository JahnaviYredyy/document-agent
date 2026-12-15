from sqlalchemy import BigInteger,DateTime,Integer,String,Text,ForeignKey,func
from sqlalchemy.orm import DeclarativeBase,Mapped,mapped_column


class Base(DeclarativeBase):
    """Base class for all declarative models"""
    pass
 
class UserModel(Base):
    """Represents a registered application user"""

    __tablename__= "users"

    id:Mapped[str]=mapped_column(String(40),primary_key=True,)
    email:Mapped[str]=mapped_column(String(255),unique=True,nullable=False,)
    hashed_password:Mapped[str]=mapped_column(Text,nullable=False,)
    created_at:Mapped[object]=mapped_column(DateTime(timezone=True),nullable=False,server_default=func.now(),)
    
class DocumentModel(Base):
    """Represents a document in the postgre SQL database"""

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
    owner_id:Mapped[str|None]=mapped_column(String(40),ForeignKey("users.id"),nullable=True,)
    preview_text:Mapped[str|None]=mapped_column(Text,nullable=True,)