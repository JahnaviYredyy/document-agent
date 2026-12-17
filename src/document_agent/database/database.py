#This file handles the connection between python and postgresql
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import sessionmaker, Session

load_dotenv()


def create_database_engine() -> Engine:
    """Creates a SQLAlchemy database engine."""

    required_variables = [
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
    ]

    config = {                                  #Reads each environment variable and stores it in dictionary
        key: os.getenv(key)
        for key in required_variables
    }

    missing = [                                 #checks whether any variabl is missing or empty
        key for key, value in config.items()
        if not value
    ]

    if missing:
        raise ValueError(
            f"Missing database configuration: {missing}"
        )

    # Build the PostgreSQL connection URL safely.
    database_url = URL.create(
        drivername="postgresql+psycopg",
        username=config["DB_USER"],
        password=config["DB_PASSWORD"],
        host=config["DB_HOST"],
        port=int(config["DB_PORT"]),
        database=config["DB_NAME"],
    )

    # Create the SQLAlchemy engine.
    engine = create_engine(
        database_url,
        pool_pre_ping=True,  #Checks whether the pooled connection is still alive before sqlaqlchemy uses it
    )

    return engine

engine = create_database_engine()

SessionLocal = sessionmaker(
    bind = engine,
    autoflush = False,
    autocommit = False,
    expire_on_commit = False,
)

def get_db_session() ->Session:
    """Creates and provides a database session"""
    return SessionLocal()


def test_connection() -> None:
    """Tests the PostgreSQL database connection."""
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))

        print("Database connection successful!")
        print(f"Test query result: {result.scalar()}")

if __name__ == "__main__":
    test_connection()
