from sqlalchemy import create engine 
from sqlalchemy import DeclarativeBase, sessionmaker

DATABASE_URL= "sqlite:///practice.db"

engine=create_engine(
    DATABASE_URL.
    echo=True
)
sessionLocal=sessionmaker( 
    bind=engine
)
class Base(DeclarativeBase):
    pass
