import datetime
import pytest
from typing import Callable
from unittest.mock import MagicMock
from sqlalchemy.orm import Session
from sqlalchemy import select
from database import model
from mailing_list.module import MailingListModule
from utils.pagination import PageParams


@pytest.fixture
def mailing_list_module() -> MailingListModule:
    """use mocked google workspace service"""
    workspace = MagicMock()
    return MailingListModule(workspace=workspace)


def create_mailing_list(
    get_session: Callable[[], Session], email: str = "test@gmail.com"
) -> int:
    with get_session() as session:
        mailing_list = model.MailingList(
            name=email,
            email=email,
        )
        session.add(mailing_list)
        session.commit()
        session.refresh(mailing_list)
        return mailing_list.mailing_list_id


def create_member(get_session: Callable[[], Session]) -> int:
    with get_session() as session:
        auth_user = model.AuthUser(
            name="User",
            email="member@gmail.com",
            permissions={},
        )
        session.add(auth_user)
        session.flush()
        session.refresh(auth_user)
        member = model.Member(
            auth_user=auth_user,
            due_date=datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(days=100),
        )
        session.add(member)
        session.commit()
        session.refresh(member)
        return member.user_id


def create_mailing_list_member(
    get_session: Callable[[], Session],
    mailing_list_id: int,
    email: str,
    member_id: int | None = None,
) -> int:
    with get_session() as session:
        mailing_list_member = model.MailingListMember(
            mailing_list_id=mailing_list_id,
            email=email,
            member_id=member_id,
        )
        session.add(mailing_list_member)
        session.commit()
        session.refresh(mailing_list_member)
        return mailing_list_member.mailing_list_member_id


def test_register_mailing_list(mock_get_session, mailing_list_module):
    mailing_list = mailing_list_module.register_mailing_list("test@gmail.com")
    assert mailing_list.email == "test@gmail.com"
    assert mailing_list.name == "test@gmail.com"


def test_get_mailing_lists(mock_get_session, mailing_list_module):
    create_mailing_list(mock_get_session, "test@gmail.com")
    create_mailing_list(mock_get_session, "123@gmail.com")

    mailing_lists = mailing_list_module.get_mailing_lists()

    assert len(mailing_lists) == 2
    assert mailing_lists[0].email == "test@gmail.com"
    assert mailing_lists[1].email == "123@gmail.com"


def test_join_mailing_list(mock_get_session, mailing_list_module):
    mailing_list_id = create_mailing_list(mock_get_session)
    member_id = create_member(mock_get_session)

    mailing_list_module.join_mailing_list(mailing_list_id, member_id)
    members = mailing_list_module.get_mailing_list_members(mailing_list_id, PageParams())

    assert members.total == 1
    assert len(members.items) == 1
    assert members.items[0].member_id == member_id
    assert members.items[0].email == "member@gmail.com"

    mailing_list_module.workspace.add_user.assert_called_once()
    user_email, google_mailing_list = (
        mailing_list_module.workspace.add_user.call_args.args
    )

    assert user_email == "member@gmail.com"
    assert google_mailing_list.email == "test@gmail.com"


def test_leave_mailing_list(mock_get_session, mailing_list_module):
    mailing_list_id = create_mailing_list(mock_get_session)
    member_id = create_member(mock_get_session)

    create_mailing_list_member(
        mock_get_session,
        mailing_list_id=mailing_list_id,
        email="member@gmail.com",
        member_id=member_id,
    )

    mailing_list_module.leave_mailing_list(mailing_list_id, member_id)
    members = mailing_list_module.get_mailing_list_members(mailing_list_id, PageParams())

    assert members.total == 0
    assert members.items == []

    mailing_list_module.workspace.remove_user.assert_called_once()

    user_email, google_mailing_list = (
        mailing_list_module.workspace.remove_user.call_args.args
    )
    assert user_email == "member@gmail.com"
    assert google_mailing_list.email == "test@gmail.com"


def test_add_member(mock_get_session, mailing_list_module):
    mailing_list_id = create_mailing_list(mock_get_session)
    member_id = create_member(mock_get_session)
    email = "member@gmail.com"
    mailing_list_module.add_member(mailing_list_id, email)

    with mock_get_session() as session:
        membership = session.execute(
            select(model.MailingListMember).where(
                model.MailingListMember.email == email,
                model.MailingListMember.mailing_list_id == mailing_list_id,
            )
        ).scalar_one()

        assert membership.email == email
        assert membership.member_id == member_id
        assert membership.mailing_list_id == mailing_list_id

    mailing_list_module.workspace.add_user.assert_called_once()
    user_email, google_mailing_list = (
        mailing_list_module.workspace.add_user.call_args.args
    )

    assert user_email == email
    assert google_mailing_list.email == "test@gmail.com"


def test_kick_member(mock_get_session, mailing_list_module):
    mailing_list_id = create_mailing_list(mock_get_session)
    member_id = create_member(mock_get_session)
    email = "member@gmail.com"

    create_mailing_list_member(
        mock_get_session,
        mailing_list_id=mailing_list_id,
        email=email,
        member_id=member_id,
    )

    mailing_list_module.kick_member(mailing_list_id=mailing_list_id, email=email)

    with mock_get_session() as session:
        membership = session.execute(
            select(model.MailingListMember).where(
                model.MailingListMember.email == email,
                model.MailingListMember.mailing_list_id == mailing_list_id,
            )
        ).scalar_one_or_none()
        assert membership is None

    mailing_list_module.workspace.remove_user.assert_called_once()
    user_email, google_mailing_list = (
        mailing_list_module.workspace.remove_user.call_args.args
    )

    assert user_email == email
    assert google_mailing_list.email == "test@gmail.com"


def test_add_email(mock_get_session, mailing_list_module):
    mailing_list_id = create_mailing_list(mock_get_session)
    mailing_list_module.add_email(mailing_list_id, "external@gmail.com")

    with mock_get_session() as session:
        membership = session.execute(
            select(model.MailingListMember).where(
                model.MailingListMember.email == "external@gmail.com"
            )
        ).scalar_one()

        assert membership.email == "external@gmail.com"
        assert membership.mailing_list_id == mailing_list_id
        assert membership.member_id is None

    mailing_list_module.workspace.add_user.assert_called_once()
    user_email, google_mailing_list = (
        mailing_list_module.workspace.add_user.call_args.args
    )

    assert user_email == "external@gmail.com"
    assert google_mailing_list.email == "test@gmail.com"


@pytest.fixture
def paged_mailing_list(mock_get_session):
    mailing_list_id = create_mailing_list(mock_get_session)
    other_list_id = create_mailing_list(mock_get_session, "other@gmail.com")
    member_id = create_member(mock_get_session)
    with mock_get_session() as session:
        # Insert in reverse email order
        session.add_all(
            model.MailingListMember(
                mailing_list_id=mailing_list_id,
                email=f"member{i:02}@gmail.com",
                member_id=member_id if i == 0 else None,
            )
            for i in reversed(range(30))
        )
        session.add(
            model.MailingListMember(
                mailing_list_id=other_list_id, email="aaa@gmail.com"
            )
        )
        session.commit()
    return mailing_list_id, member_id


def test_members_default_page(test_server, paged_mailing_list):
    mailing_list_id, member_id = paged_mailing_list
    response = test_server.get(f"/mailing-lists/{mailing_list_id}/members")
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 30
    assert [row["email"] for row in page["items"]] == [
        f"member{i:02}@gmail.com" for i in range(25)
    ]
    assert page["items"][0] == {
        "mailing_list_id": mailing_list_id,
        "email": "member00@gmail.com",
        "member_id": member_id,
    }
    assert page["items"][1]["member_id"] is None


@pytest.mark.parametrize("order", ["asc", "desc"])
def test_members_email_sort_and_paging(test_server, paged_mailing_list, order):
    mailing_list_id, _ = paged_mailing_list
    emails = []
    for page in range(3):
        response = test_server.get(
            f"/mailing-lists/{mailing_list_id}/members",
            params={"page": page, "page_size": 11, "sort": "email", "order": order},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["total"] == 30
        assert len(result["items"]) == (11 if page < 2 else 8)
        assert all(row["mailing_list_id"] == mailing_list_id for row in result["items"])
        emails.extend(row["email"] for row in result["items"])
    expected = [f"member{i:02}@gmail.com" for i in range(30)]
    assert emails == (expected if order == "asc" else expected[::-1])


def test_members_empty_list(test_server, mock_get_session):
    mailing_list_id = create_mailing_list(mock_get_session)
    response = test_server.get(f"/mailing-lists/{mailing_list_id}/members")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_members_missing_list(test_server):
    response = test_server.get("/mailing-lists/999/members")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_members_past_last_page(test_server, paged_mailing_list):
    mailing_list_id, _ = paged_mailing_list
    response = test_server.get(
        f"/mailing-lists/{mailing_list_id}/members", params={"page": 2}
    )
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 30}


@pytest.mark.parametrize(
    ("params", "status"),
    [
        ({"sort": "member_id"}, 400),
        ({"page": -1}, 422),
        ({"page_size": 0}, 422),
        ({"page_size": 101}, 422),
        ({"order": "invalid"}, 422),
    ],
)
def test_members_invalid_parameters(test_server, params, status):
    assert test_server.get("/mailing-lists/999/members", params=params).status_code == status
