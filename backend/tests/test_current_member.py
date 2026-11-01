from datetime import datetime, timedelta, timezone

import pytest

from database import model
from tests.conftest import TEST_USER_ID


MEMBER_ROUTES: list[tuple[str, str, dict | None]] = [
    ("GET", "/members/me", None),
    ("PATCH", "/members/me", {"tags": []}),
    ("GET", "/members?q=cybernetics", None),
    ("GET", "/members/1", None),
    ("GET", "/member-matching", None),
    ("POST", "/member-matching/dismiss", {"suggested_member_id": 1}),
    ("POST", "/member-matching/opt-out", None),
    ("POST", "/member-matching/opt-in", None),
]


@pytest.fixture
def membership_records(mock_get_session):
    due_date = datetime.now(timezone.utc) + timedelta(days=30)
    with mock_get_session() as session:
        session.add(model.AuthUser(user_id=1, email="target@example.com"))
        session.add_all(
            [
                model.Member(user_id=TEST_USER_ID, due_date=due_date),
                model.Member(user_id=1, due_date=due_date),
                model.Profile(member_id=TEST_USER_ID, content={}, tags=[]),
            ]
        )
        session.commit()


@pytest.mark.parametrize("method,path,body", MEMBER_ROUTES)
@pytest.mark.parametrize("membership_state", ["missing", "inactive"])
def test_member_routes_require_active_membership(
    test_server, mock_get_session, method, path, body, membership_state
):
    if membership_state == "inactive":
        with mock_get_session() as session:
            session.add(
                model.Member(
                    user_id=TEST_USER_ID,
                    active=False,
                    due_date=datetime.now(timezone.utc) + timedelta(days=30),
                )
            )
            session.commit()

    response = test_server.request(method, path, json=body)

    assert response.status_code == 403
    assert response.json()["detail"] == "A current membership is required"


@pytest.mark.logged_out
@pytest.mark.parametrize("method,path,body", MEMBER_ROUTES)
def test_member_routes_require_authentication(test_server, method, path, body):
    response = test_server.request(method, path, json=body)

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"


@pytest.mark.parametrize("method,path,body", MEMBER_ROUTES)
@pytest.mark.parametrize("overdue", [False, True])
def test_active_members_can_access_member_routes(
    test_server, mock_get_session, membership_records, method, path, body, overdue
):
    if overdue:
        # Passing the due date does not remove access during the grace period.
        with mock_get_session() as session:
            session.get(model.Member, TEST_USER_ID).due_date = datetime.now(
                timezone.utc
            ) - timedelta(days=1)
            session.commit()

    response = test_server.request(method, path, json=body)

    assert response.status_code == 200


def test_deactivation_blocks_an_already_authenticated_member(
    test_server, mock_get_session, membership_records
):
    assert test_server.get("/members/me").status_code == 200

    with mock_get_session() as session:
        session.get(model.Member, TEST_USER_ID).active = False
        session.commit()

    assert test_server.get("/members/me").status_code == 403
    # Inactive users still need their membership details to purchase again.
    assert test_server.get("/membership").status_code == 200
