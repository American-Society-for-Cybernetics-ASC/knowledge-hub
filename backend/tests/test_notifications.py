from fastapi.testclient import TestClient
from datetime import datetime, timezone
import pytest
from sqlalchemy.orm import Session
from typing import Callable

from database import model
from notifications.module import NotificationsModule, NotificationData
from .conftest import TEST_USER_ID


def test_create_and_get_notification(
    test_server: TestClient, mock_get_session: Callable[[], Session]
):
    """Test creating a notification and retrieving it"""
    with mock_get_session() as session:
        # Create a user first
        user = model.AuthUser(
            email="test@example.com",
            hash_password="hashed",
            totp_enabled=False,
        )
        session.add(user)
        session.commit()
        session.refresh(user)

    # Create a notification directly via module
    NotificationsModule().create_notification(
        NotificationData(
            user_id=user.user_id,
            subject="Application Approved",
            message="Your application has been approved.",
        ),
        email_provider=None,
    )

    # Get notifications
    response = test_server.get(f"/notifications/?user_id={user.user_id}")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    data = response.json()["items"]
    assert len(data) == 1
    assert data[0]["subject"] == "Application Approved"
    assert data[0]["message"] == "Your application has been approved."
    assert not data[0]["read"]


def test_filter_unread_notifications(
    test_server: TestClient, mock_get_session: Callable[[], Session]
):
    """Test filtering notifications by unread status"""
    with mock_get_session() as session:
        user = model.AuthUser(
            email="test@example.com",
            hash_password="hashed",
            totp_enabled=False,
        )
        session.add(user)
        session.commit()
        session.refresh(user)

    # Add one unread and one read notification
    session.add(
        model.Notification(
            user_id=user.user_id,
            subject="Unread",
            message="Unread notification",
            read=False,
        )
    )
    session.add(
        model.Notification(
            user_id=user.user_id,
            subject="Read",
            message="Read notification",
            read=True,
        )
    )
    session.commit()

    # Filter by unread
    response = test_server.get(
        f"/notifications/?user_id={user.user_id}&unread_only=true"
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    data = response.json()["items"]
    assert len(data) == 1
    assert data[0]["subject"] == "Unread"


def test_mark_notification_as_read(
    test_server: TestClient, mock_get_session: Callable[[], Session]
):
    """Test marking a notification as read"""
    with mock_get_session() as session:
        user = model.AuthUser(
            email="test@example.com",
            hash_password="hashed",
            totp_enabled=False,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        user_id = user.user_id

        notification = model.Notification(
            user_id=user_id,
            subject="Test",
            message="Test notification",
            read=False,
        )
        session.add(notification)
        session.commit()
        session.refresh(notification)
        notification_id = notification.notification_id

    # Mark as read
    response = test_server.patch(f"/notifications/{notification_id}/read")
    assert response.status_code == 200
    assert response.json()["message"] == "Notification marked as read."

    # Verify it is now read
    response = test_server.get(f"/notifications/?user_id={user_id}&unread_only=true")
    assert response.json() == {"items": [], "total": 0}


def test_mark_nonexistent_notification(test_server: TestClient):
    """Test that marking a nonexistent notification returns 404"""
    response = test_server.patch("/notifications/99999/read")
    assert response.status_code == 404


@pytest.fixture
def notification_history(mock_get_session):
    with mock_get_session() as session:
        session.add(model.AuthUser(user_id=1, email="other@example.com"))
        session.add_all(
            [
                model.Notification(
                    notification_id=index,
                    user_id=TEST_USER_ID,
                    subject=f"Notification {index}",
                    message="Notification body",
                    read=index == 2,
                    created_at=datetime(2026, 1, day, tzinfo=timezone.utc),
                )
                for index, day in enumerate([1, 2, 2, 3], start=1)
            ]
        )
        session.add(
            model.Notification(
                notification_id=5,
                user_id=1,
                subject="Another user's notification",
                message="Not part of this user's total",
                read=False,
            )
        )
        session.commit()


def test_notification_pages_newest_first(test_server, notification_history):
    params = {"user_id": TEST_USER_ID, "page_size": 2}
    response = test_server.get("/notifications/", params=params)
    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert [n["notification_id"] for n in response.json()["items"]] == [4, 3]

    response = test_server.get("/notifications/", params={**params, "page": 1})
    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert [n["notification_id"] for n in response.json()["items"]] == [2, 1]


@pytest.mark.parametrize(
    "order, expected",
    [
        ("asc", [1, 2, 3, 4]),
        ("desc", [4, 3, 2, 1]),
    ],
)
def test_notification_sort(test_server, notification_history, order, expected):
    response = test_server.get(
        "/notifications/",
        params={
            "user_id": TEST_USER_ID,
            "sort": "created_at",
            "order": order,
        },
    )
    assert response.status_code == 200
    assert [n["notification_id"] for n in response.json()["items"]] == expected


def test_unread_notification_page_counts_all_matches(test_server, notification_history):
    response = test_server.get(
        "/notifications/",
        params={
            "user_id": TEST_USER_ID,
            "unread_only": True,
            "page_size": 1,
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert [n["notification_id"] for n in response.json()["items"]] == [4]
    assert not response.json()["items"][0]["read"]


def test_notification_read_updates_filtered_total(test_server, notification_history):
    assert test_server.patch("/notifications/4/read").status_code == 200
    response = test_server.get(
        "/notifications/",
        params={
            "user_id": TEST_USER_ID,
            "unread_only": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert [n["notification_id"] for n in response.json()["items"]] == [3, 1]


def test_notification_unknown_sort(test_server):
    response = test_server.get(
        "/notifications/",
        params={
            "user_id": TEST_USER_ID,
            "sort": "unknown",
        },
    )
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
def test_notification_invalid_pagination(test_server, params):
    response = test_server.get(
        "/notifications/",
        params={
            "user_id": TEST_USER_ID,
            **params,
        },
    )
    assert response.status_code == 422


def test_notification_empty_page_keeps_total(test_server, notification_history):
    response = test_server.get(
        "/notifications/",
        params={
            "user_id": TEST_USER_ID,
            "page": 10,
        },
    )
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 4}


def test_notification_empty_history(test_server):
    response = test_server.get("/notifications/", params={"user_id": TEST_USER_ID})
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}
