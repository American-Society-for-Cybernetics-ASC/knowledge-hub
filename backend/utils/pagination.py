from collections.abc import Mapping
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import Select, func, inspect, select
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.elements import ColumnElement

from utils import BaseModel


class PageParams(BaseModel):
    """Validated query parameters."""

    page: int = Field(default=0, ge=0)
    page_size: int = Field(default=25, ge=1, le=100)
    sort: str | None = None
    order: Literal["asc", "desc"] = "asc"


class Page[T](BaseModel):
    """Page of response items and the total no. of matching items."""

    items: list[T]
    total: int


def paginate[T](
    session: Session,
    stmt: Select[tuple[T]],
    params: PageParams,
    sortable: Mapping[str, ColumnElement[Any] | InstrumentedAttribute[Any]],
    default_sort: str,
) -> tuple[list[T], int]:
    """
    Paginate a SQL query.
    """
    # Validate the sort key
    sort = params.sort if params.sort is not None else default_sort
    if sort not in sortable:
        raise HTTPException(status_code=400, detail=f"Unknown sort key: {sort}")

    # Get the column to sort by and the primary key(s) of the entity
    column = sortable[sort]
    entity = stmt.column_descriptions[0]["entity"]
    primary_keys = inspect(entity).primary_key

    # Build the ordering list: first by the sort column, then by primary key(s)
    columns = [column, *primary_keys]
    ordering = [c.desc() if params.order == "desc" else c.asc() for c in columns]

    # Remove any existing ordering from the statement
    stmt = stmt.order_by(None)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(*ordering)
        .offset(params.page * params.page_size)
        .limit(params.page_size)
    ).all()
    return list(rows), total
