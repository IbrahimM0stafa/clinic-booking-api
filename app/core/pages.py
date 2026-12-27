"""Long lists arrive in pages. Spring equivalent: Pageable and Page."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)  # how many to return
    offset: int = Field(default=0, ge=0)  # how many to skip


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int  # on all pages together
