from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from typing import Callable
import pytest

from audit_log.model import PermissionCategory
from auth_module import PermissionTier, Permissions
import database.model as model
from .conftest import TEST_USER_ID


def test_permissions(test_server: TestClient, mock_get_session: Callable[[], Session]):
    with mock_get_session() as session:
        session.add(
            model.AuditLog(permission_category=PermissionCategory.PAYMENT, log="1")
        )
        session.add(
            model.AuditLog(permission_category=PermissionCategory.MAIL, log="2")
        )
        session.get_one(model.AuthUser, 0).permissions = Permissions(
            tier=PermissionTier.adminstrator
        ).model_dump(mode="json")
        session.commit()

    response = test_server.get("/audit_log")
    assert response.status_code == 200
    response = response.json()["items"]
    assert isinstance(response, list)
    assert len(response) == 2

    with mock_get_session() as session:
        session.get_one(model.AuthUser, 0).permissions = Permissions(
            children={"mail": Permissions(tier=PermissionTier.manager)}
        ).model_dump(mode="json")
        session.commit()

    response = test_server.get("/audit_log")
    assert response.status_code == 200
    response = response.json()["items"]
    assert isinstance(response, list)
    assert len(response) == 1


def test_time_queries(test_server: TestClient, mock_get_session: Callable[[], Session]):
    with mock_get_session() as session:
        session.add(
            model.AuditLog(
                permission_category=PermissionCategory.PAYMENT,
                log="1",
                timestamp=datetime(2020, 1, 1, tzinfo=timezone.utc),
            )
        )
        session.add(
            model.AuditLog(
                permission_category=PermissionCategory.MAIL,
                log="2",
                timestamp=datetime(2021, 1, 1, tzinfo=timezone.utc),
            )
        )
        session.commit()

    # --- Reject timezoneless data ---
    response = test_server.get("/audit_log?before=2020-06-01T00:00:00")
    assert response.status_code == 400

    response = test_server.get("/audit_log?after=2020-06-01T00:00:00")
    assert response.status_code == 400

    # --- Accept valid requests, and respond correctly ---
    response = test_server.get("/audit_log")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 2

    response = test_server.get("/audit_log?before=2020-06-01T00:00:00Z")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1

    response = test_server.get("/audit_log?after=2020-06-01T00:00:00Z")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1

    response = test_server.get("/audit_log?before=2020-06-01T00:00:00Z")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1

    response = test_server.get(
        "/audit_log?after=2020-06-01T00:00:00Z&before=2020-06-02T00:00:00Z"
    )
    assert response.status_code == 200
    assert len(response.json()["items"]) == 0

    response = test_server.get(
        "/audit_log?after=2019-12-31T00:00:00Z&before=2020-01-02T00:00:00Z"
    )
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1


def test_category_queries(
    test_server: TestClient, mock_get_session: Callable[[], Session]
):
    with mock_get_session() as session:
        session.add(
            model.AuditLog(
                permission_category=PermissionCategory.PAYMENT,
                log="1",
                timestamp=datetime(2020, 1, 1, tzinfo=timezone.utc),
            )
        )
        session.add(
            model.AuditLog(
                permission_category=PermissionCategory.MAIL,
                log="2",
                timestamp=datetime(2021, 1, 1, tzinfo=timezone.utc),
            )
        )
        session.commit()
    response = test_server.get("/audit_log")
    assert len(response.json()["items"]) == 2

    response = test_server.get(f"/audit_log?category={PermissionCategory.MAIL.value}")
    assert len(response.json()["items"]) == 1

    response = test_server.get(
        f"/audit_log?category={PermissionCategory.MAIL.value}&category={PermissionCategory.PAYMENT.value}"
    )
    assert len(response.json()["items"]) == 2

    response = test_server.get("/audit_log?category=invalid")
    assert response.status_code == 422  # "Unprocessable entity"

    # You can't query a category that you don't have permission for
    with mock_get_session() as session:
        session.get_one(model.AuthUser, 0).permissions = Permissions().model_dump(
            mode="json"
        )
        session.commit()

    response = test_server.get(
        f"/audit_log?category={PermissionCategory.MAIL.value}&category={PermissionCategory.PAYMENT.value}"
    )
    assert response.status_code == 401


@pytest.fixture
def audit_history(mock_get_session):
    with mock_get_session() as session:
        # Add 4 audit logs to the db
        session.add_all(
            [
                model.AuditLog(
                    auth_log_id=index,
                    permission_category=category,
                    log=message,
                    timestamp=datetime(2026, 1, day, tzinfo=timezone.utc),
                )
                for index, (day, category, message) in enumerate(
                    [
                        (1, PermissionCategory.PAYMENT, "Older payment entry"),
                        (2, PermissionCategory.MAIL, "Identical audit entry"),
                        (2, PermissionCategory.MAIL, "Identical audit entry"),
                        (3, PermissionCategory.AUTH, "Newest auth entry"),
                    ],
                    start=1,
                )
            ]
        )
        session.commit()


def test_audit_pages_newest_first(test_server, audit_history):
    response = test_server.get("/audit_log", params={"page_size": 2})
    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert [log["id"] for log in response.json()["items"]] == [4, 3]

    response = test_server.get("/audit_log", params={"page": 1, "page_size": 2})
    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert [log["id"] for log in response.json()["items"]] == [2, 1]


@pytest.mark.parametrize(
    "sort, ascending_ids",
    [
        ("timestamp", [1, 2, 3, 4]),
        ("category", [4, 2, 3, 1]),
    ],
)
@pytest.mark.parametrize("order", ["asc", "desc"])
def test_audit_sort(test_server, audit_history, sort, ascending_ids, order):
    response = test_server.get("/audit_log", params={"sort": sort, "order": order})
    assert response.status_code == 200
    expected = ascending_ids if order == "asc" else list(reversed(ascending_ids))
    assert [log["id"] for log in response.json()["items"]] == expected


def test_audit_combined_filters_count_all_matches(test_server, audit_history):
    response = test_server.get(
        "/audit_log",
        params={
            "category": "mail",
            "before": "2026-01-03T00:00:00Z",
            "after": "2026-01-01T00:00:00Z",
            "page_size": 1,
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert [log["id"] for log in response.json()["items"]] == [3]


def test_audit_permissions_filter_before_paging(
    test_server, mock_get_session, audit_history
):
    with mock_get_session() as session:
        session.get_one(model.AuthUser, TEST_USER_ID).permissions = Permissions(
            children={"mail": Permissions(tier=PermissionTier.manager)}
        ).model_dump(mode="json")
        session.commit()

    response = test_server.get("/audit_log", params={"page_size": 1})
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert [log["id"] for log in response.json()["items"]] == [3]
    assert test_server.get("/audit_log", params={"category": "auth"}).status_code == 401


def test_audit_unknown_sort(test_server):
    response = test_server.get("/audit_log", params={"sort": "unknown"})
    assert response.status_code == 400


@pytest.mark.parametrize(
    "params",
    [
        {"page": -1},
        {"page_size": 0},
        {"page_size": 101},
        {"order": "invalid"},
    ],
)
def test_audit_invalid_pagination(test_server, params):
    assert test_server.get("/audit_log", params=params).status_code == 422


def test_audit_empty_page_keeps_total(test_server, audit_history):
    response = test_server.get("/audit_log", params={"page": 10})
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 4}


def test_audit_empty_history(test_server):
    response = test_server.get("/audit_log")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}
