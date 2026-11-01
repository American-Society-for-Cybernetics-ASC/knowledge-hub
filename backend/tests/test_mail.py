from datetime import datetime, timedelta, timezone

import pytest

from auth_module import PermissionTier, Permissions
from database.model import AuthUser, FailedEmailTable, MailSender
from utils.pagination import PageParams

from .conftest import TEST_USER_ID
from .mock_mail_provider import MockMailManager
from mail.model import Email
from mail import mail_module


def test_email_failure(
    test_server,
    mock_get_session,
    mock_mail_manager: MockMailManager,
    mock_mail_provider,
):
    """Test that a failed email gets recorded in the database"""
    mock_mail_manager.fail_next_n_mail(1)

    with mock_get_session() as session:
        provider = session.get(MailSender, mock_mail_provider)
        mail_module.send_mail(
            session,
            Email(
                recipients=["A", "B"],
                subject="Subject",
                content="Content",
            ),
            provider,
        )

        assert len(mock_mail_manager.sent_mail()) == 0
        assert (
            mail_module.get_failed_emails(session, PageParams()).items[0].email.content
            == "Content"
        )
        # Content gets redacted when exposed publicly
        response = test_server.get("/mail/failed")
        assert response.status_code == 200
        assert response.json()["total"] == 1
        assert "content" not in response.json()["items"][0]["email"]


@pytest.fixture
def failed_email_history(mock_get_session):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    # Add 30 failed emails to db
    with mock_get_session() as session:
        session.add_all(
            FailedEmailTable(
                id=i + 1,
                last_sent=start + timedelta(days=i // 2),
                retries=i,
                email=Email(
                    recipients=["recipient@example.com"],
                    subject=f"Failed email {i + 1}",
                    content="Private message body",
                ).model_dump(mode="json"),
                error="Send failed",
            )
            for i in range(30)
        )
        session.commit()


def test_failed_emails_default_page(test_server, failed_email_history):
    response = test_server.get("/mail/failed")
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 30
    assert [row["id"] for row in page["items"]] == list(range(30, 5, -1))
    assert all("content" not in row["email"] for row in page["items"])
    row = page["items"][0]
    assert row["email"] == {
        "recipients": ["recipient@example.com"],
        "subject": "Failed email 30",
    }
    assert row["retries"] == 29
    assert row["error"] == "Send failed"


@pytest.mark.parametrize("order", ["asc", "desc"])
def test_failed_emails_date_sort_and_pages(test_server, failed_email_history, order):
    ids = []
    for page in range(10):
        response = test_server.get(
            "/mail/failed",
            params={"page": page, "page_size": 3, "sort": "last_sent", "order": order},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["total"] == 30
        assert len(result["items"]) == 3
        ids.extend(row["id"] for row in result["items"])
    expected = list(range(1, 31))
    assert ids == (expected if order == "asc" else expected[::-1])


@pytest.mark.parametrize(
    ("params", "status"),
    [
        ({"sort": "subject"}, 400),
        ({"page": -1}, 422),
        ({"page_size": 0}, 422),
        ({"page_size": 101}, 422),
        ({"order": "invalid"}, 422),
    ],
)
def test_failed_emails_invalid_parameters(test_server, params, status):
    assert test_server.get("/mail/failed", params=params).status_code == status


def test_failed_emails_empty(test_server):
    response = test_server.get("/mail/failed")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_failed_emails_past_last_page(test_server, failed_email_history):
    response = test_server.get("/mail/failed", params={"page": 2})
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 30}


def test_failed_emails_requires_manager(test_server, mock_get_session):
    with mock_get_session() as session:
        session.get_one(AuthUser, TEST_USER_ID).permissions = Permissions(
            tier=PermissionTier.moderator
        ).model_dump(mode="json")
        session.commit()
    assert test_server.get("/mail/failed").status_code == 401


@pytest.mark.logged_out
def test_failed_emails_requires_login(test_server):
    assert test_server.get("/mail/failed").status_code == 401
