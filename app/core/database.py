"""Database connection. Spring equivalent: the DataSource and EntityManager beans."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every table class inherits from this."""


def get_db() -> Iterator[Session]:
    """Give each request its own session and close it afterwards."""
    with SessionLocal() as db:
        yield db


# Depends(get_db) is FastAPI's dependency injection, similar to @Autowired.
Db = Annotated[Session, Depends(get_db)]
