"""Database connection. Spring equivalent: the DataSource and EntityManager beans."""

from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# pool_pre_ping tests a connection before using it. The hosted database closes idle ones
# when it goes to sleep, and the next request would fail without this.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every table class inherits from this."""


def get_db() -> Iterator[Session]:
    """Give each request its own session and close it afterwards."""
    with SessionLocal() as db:
        yield db


# Depends(get_db) is FastAPI's dependency injection, similar to @Autowired.
Db = Annotated[Session, Depends(get_db)]


def violated_constraint(exc: IntegrityError) -> str | None:
    """Name of the database rule that was broken, such as "ex_slot_no_overlap"."""
    # exc.orig is the original error from psycopg, the PostgreSQL driver.
    if isinstance(exc.orig, psycopg.Error):
        return exc.orig.diag.constraint_name
    return None
