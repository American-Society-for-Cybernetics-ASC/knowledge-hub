import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from utils.pagination import Page, PageParams, paginate


class Base(DeclarativeBase):
    pass


class Item(Base):
    __tablename__ = "pagination_test_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    category: Mapped[str]


@pytest.fixture
def session():
    # An isolated table
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all(
            [
                Item(id=1, name="Beta", category="a"),
                Item(id=2, name="Alpha", category="b"),
                Item(id=3, name="Alpha", category="a"),
                Item(id=4, name="Gamma", category="b"),
            ]
        )
        session.commit()
        yield session
    engine.dispose()


SORTABLE = {"name": Item.name, "id": Item.id}


def test_defaults():
    assert PageParams().model_dump() == {
        "page": 0,
        "page_size": 25,
        "sort": None,
        "order": "asc",
    }
    assert Page[int](items=[1, 2], total=4).model_dump() == {
        "items": [1, 2],
        "total": 4,
    }


@pytest.mark.parametrize(
    "values",
    [
        {"page": -1},
        {"page_size": 0},
        {"page_size": 101},
        {"order": "invalid"},
    ],
)
def test_invalid_params(values):
    with pytest.raises(ValidationError):
        PageParams.model_validate(values)


@pytest.mark.parametrize("size", [1, 100])
def test_page_size_boundaries(size):
    assert PageParams(page_size=size).page_size == size


def test_page_size_total_and_default_sort(session):
    rows, total = paginate(
        session, select(Item), PageParams(page_size=2), SORTABLE, "name"
    )
    assert [row.id for row in rows] == [2, 3]
    assert total == 4


def test_next_page(session):
    rows, total = paginate(
        session, select(Item), PageParams(page=1, page_size=2), SORTABLE, "name"
    )
    assert [row.id for row in rows] == [1, 4]
    assert total == 4


@pytest.mark.parametrize(
    "order, expected",
    [
        ("asc", [2, 3, 1, 4]),
        ("desc", [4, 1, 3, 2]),
    ],
)
def test_sort_and_primary_key_tiebreaker(session, order, expected):
    ids = []
    for page in range(4):
        rows, _ = paginate(
            session,
            select(Item),
            PageParams(page=page, page_size=1, sort="name", order=order),
            SORTABLE,
            "id",
        )
        ids.extend(row.id for row in rows)
    assert ids == expected


def test_filters_apply_to_rows_and_total(session):
    rows, total = paginate(
        session,
        select(Item).where(Item.category == "a"),
        PageParams(page_size=1),
        SORTABLE,
        "name",
    )
    assert [row.id for row in rows] == [3]
    assert total == 2


def test_replaces_existing_order(session):
    rows, _ = paginate(
        session,
        select(Item).order_by(Item.id.desc()),
        PageParams(sort="id"),
        SORTABLE,
        "name",
    )
    assert [row.id for row in rows] == [1, 2, 3, 4]


@pytest.mark.parametrize("sort", ["unknown", "", "name; DROP TABLE items"])
def test_unknown_sort_returns_400(session, sort):
    with pytest.raises(HTTPException) as error:
        paginate(session, select(Item), PageParams(sort=sort), SORTABLE, "name")
    assert error.value.status_code == 400


def test_page_past_end_keeps_total(session):
    rows, total = paginate(session, select(Item), PageParams(page=10), SORTABLE, "name")
    assert rows == []
    assert total == 4


def test_no_matches(session):
    rows, total = paginate(
        session,
        select(Item).where(Item.category == "missing"),
        PageParams(),
        SORTABLE,
        "name",
    )
    assert rows == []
    assert total == 0
