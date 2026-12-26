"""Database connection. Spring equivalent: the datasource settings in application.yml."""

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg://clinic:clinic@localhost:5432/clinic"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every table class inherits from this."""


def get_db() -> Iterator[Session]:
    """Give each request its own session and close it afterwards."""
    with SessionLocal() as db:
        yield db
