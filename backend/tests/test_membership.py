import datetime
from uuid import UUID

from fastapi.testclient import TestClient
import pytest

from database.module_configs import MembershipsConfig
from utils.module_config import get_module_config
from database.types import ApplicationStatus, PermissionCategory
from .conftest import TEST_USER_ID
from database import model as dbmodel
from auth_module import Permissions, PermissionTier
from membership import membership_module


@pytest.fixture()
def mock_application(mock_get_session, mock_member_type) -> int:
    with mock_get_session() as session:
        application = dbmodel.MembershipApplication(
            user_id=TEST_USER_ID,
            member_type_id=mock_member_type,
            status=ApplicationStatus.APPROVED,
            content="example application",
        )
        session.add(application)
        session.commit()
        session.refresh(application)
        return application.application_id


@pytest.fixture()
def mock_member(mock_get_session) -> int:
    with mock_get_session() as session:
        member = dbmodel.Member(
            user_id=TEST_USER_ID,
            due_date=datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(days=10),
            member_type_id=None,
        )
        session.add(member)
        session.commit()
        session.refresh(member)
        return member.user_id


def test_full_cycle(
    mock_payment_provider: UUID, mock_application: int, test_server: TestClient
):
    response = test_server.get("/membership")
    assert response.status_code == 200
    assert response.json() is None  # Not a member

    response = test_server.post(
        "/membership/purchase", json={"application_id": mock_application}
    )
    assert response.status_code == 200, f"{response.content.decode()}"
    payment = response.json()

    response = test_server.post(
        "/payments/transactions",
        json={"provider_id": str(mock_payment_provider), "payment_id": payment["id"]},
    )
    assert response.status_code == 200
    transaction = response.json()

    response = test_server.post(
        f"/payments/transactions/{transaction['id']}/confirm",
    )
    assert response.status_code == 200

    response = test_server.get("/membership")
    assert response.status_code == 200  # Now a member


def test_cancel(test_server: TestClient, mock_member):
    response = test_server.get("/membership")
    assert response.status_code == 200
    assert not response.json()["cancelling"]

    test_server.post("/membership/cancel")
    assert response.status_code == 200

    response = test_server.get("/membership")
    assert response.status_code == 200
    assert response.json()["cancelling"]

    test_server.post("/membership/uncancel")
    assert response.status_code == 200

    response = test_server.get("/membership")
    assert response.status_code == 200
    assert not response.json()["cancelling"]


def test_update(test_server: TestClient, mock_member, mock_application):
    response = test_server.get("/membership")
    assert response.status_code == 200
    assert response.json()["member_type"] is None

    response = test_server.post(
        "/membership/update", json={"application_id": mock_application}
    )
    assert response.status_code == 200

    response = test_server.get("/membership")
    assert response.status_code == 200
    assert response.json()["member_type"] is not None


def test_renew(
    test_server: TestClient, mock_member, mock_application, mock_payment_provider
):
    response = test_server.get("/membership")
    assert response.status_code == 200
    assert response.json()["member_type"] is None
    current_membership_duration = response.json()["due_date"]

    # Not currently renewable
    response = test_server.post("/membership/renew")
    assert response.status_code == 400

    # Update member_type
    response = test_server.post(
        "/membership/update", json={"application_id": mock_application}
    )
    assert response.status_code == 200

    # Successfully create the payment
    response = test_server.post("/membership/renew")
    assert response.status_code == 200
    payment = response.json()

    response = test_server.post(
        "/payments/transactions",
        json={"provider_id": str(mock_payment_provider), "payment_id": payment["id"]},
    )
    assert response.status_code == 200
    transaction = response.json()

    response = test_server.post(
        f"/payments/transactions/{transaction['id']}/confirm",
    )
    assert response.status_code == 200

    response = test_server.get("/membership")
    assert response.status_code == 200
    assert response.json()["due_date"] > current_membership_duration


def test_dues_notifications(
    test_server: TestClient,
    monkeypatch,
    mock_get_session,
    mock_mail_manager,
    mock_mail_provider,
):
    with mock_get_session() as session:
        config = get_module_config(session, MembershipsConfig)
        config.email_provider_id = mock_mail_provider

        member = dbmodel.Member(
            user_id=TEST_USER_ID,
            due_date=datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(days=365),
            member_type_id=None,
        )
        session.add(member)

        session.commit()

    time = datetime.datetime.now(datetime.timezone.utc)

    with monkeypatch.context() as m:
        m.setattr(
            "cron.cron_module._now",
            lambda: time,
        )
        m.setattr(
            "membership.membership_module._now",
            lambda: time,
        )

        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_mail_manager.sent_mail()) == 0

        time += datetime.timedelta(days=336)
        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_mail_manager.sent_mail()) == 1

        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_mail_manager.sent_mail()) == 1

        time += datetime.timedelta(days=30)
        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_mail_manager.sent_mail()) == 2
        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_mail_manager.sent_mail()) == 2

        time += datetime.timedelta(days=22)
        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_mail_manager.sent_mail()) == 3
        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_mail_manager.sent_mail()) == 3


@pytest.fixture
def membership_history(mock_get_session):
    standard_id = UUID("aaaaaaaa-0000-0000-0000-000000000001")
    student_id = UUID("bbbbbbbb-0000-0000-0000-000000000002")
    # Add 5 members to the database
    with mock_get_session() as session:
        session.add_all(
            [
                dbmodel.MemberType(id=standard_id, name="Standard", price=1000),
                dbmodel.MemberType(id=student_id, name="Student", price=500),
            ]
        )
        for index, (name, email, day, type_id, active, cancelling) in enumerate(
            [
                ("alex", "sonion@example.com", 3, standard_id, True, False),
                ("alex", "bravo@example.com", 1, standard_id, False, False),
                (None, "charlie@example.com", 2, student_id, True, True),
                ("", "alpha@example.com", 2, student_id, False, False),
                ("dana", "delta@example.com", 4, None, True, False),
            ],
            start=1,
        ):
            session.add(dbmodel.AuthUser(user_id=index, name=name, email=email))
            session.add(
                dbmodel.Member(
                    user_id=index,
                    due_date=datetime.datetime(
                        2026, 1, day, tzinfo=datetime.timezone.utc
                    ),
                    member_type_id=type_id,
                    active=active,
                    cancelling=cancelling,
                )
            )
        session.commit()
    return standard_id, student_id


def test_membership_pages_by_name(test_server, membership_history):
    response = test_server.get("/membership/admin/members", params={"page_size": 2})
    assert response.status_code == 200
    assert response.json()["total"] == 5
    assert [m["email"] for m in response.json()["items"]] == [
        "sonion@example.com",
        "bravo@example.com",
    ]

    response = test_server.get(
        "/membership/admin/members", params={"page": 1, "page_size": 2}
    )
    assert response.status_code == 200
    assert response.json()["total"] == 5
    assert [m["email"] for m in response.json()["items"]] == [
        "alpha@example.com",
        "charlie@example.com",
    ]


@pytest.mark.parametrize(
    "sort, ascending_emails",
    [
        ("name", ["sonion", "bravo", "alpha", "charlie", "delta"]),
        ("email", ["alpha", "bravo", "charlie", "delta", "sonion"]),
        ("due_date", ["bravo", "charlie", "alpha", "sonion", "delta"]),
    ],
)
@pytest.mark.parametrize("order", ["asc", "desc"])
def test_membership_list_sort(
    test_server, membership_history, sort, ascending_emails, order
):
    response = test_server.get(
        "/membership/admin/members", params={"sort": sort, "order": order}
    )
    assert response.status_code == 200
    expected = ascending_emails if order == "asc" else list(reversed(ascending_emails))
    assert [m["email"] for m in response.json()["items"]] == [
        f"{name}@example.com" for name in expected
    ]


def test_membership_type_filter_counts_all_matches(test_server, membership_history):
    standard_id, _ = membership_history
    response = test_server.get(
        "/membership/admin/members",
        params={
            "member_type": str(standard_id),
            "page_size": 1,
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert [m["email"] for m in response.json()["items"]] == ["sonion@example.com"]


@pytest.mark.parametrize(
    "active, expected",
    [
        (True, ["sonion", "charlie", "delta"]),
        (False, ["bravo", "alpha"]),
    ],
)
def test_membership_active_filter(test_server, membership_history, active, expected):
    response = test_server.get("/membership/admin/members", params={"active": active})
    assert response.status_code == 200
    assert response.json()["total"] == len(expected)
    assert [m["email"] for m in response.json()["items"]] == [
        f"{name}@example.com" for name in expected
    ]


def test_membership_combined_filters(test_server, membership_history):
    _, student_id = membership_history
    response = test_server.get(
        "/membership/admin/members",
        params={
            "member_type": str(student_id),
            "active": False,
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["email"] == "alpha@example.com"


def test_membership_missing_name_and_type(test_server, membership_history):
    response = test_server.get("/membership/admin/members")
    assert response.status_code == 200
    members = {m["email"]: m for m in response.json()["items"]}
    # Null and empty names must display and sort using the email fallback.
    assert members["charlie@example.com"]["display_name"] == "charlie@example.com"
    assert members["alpha@example.com"]["display_name"] == "alpha@example.com"
    assert members["charlie@example.com"]["cancelling"]
    assert members["delta@example.com"]["member_type"] is None


def test_membership_unknown_sort(test_server):
    response = test_server.get("/membership/admin/members", params={"sort": "unknown"})
    assert response.status_code == 400


@pytest.mark.parametrize(
    "params",
    [
        {"page": -1},
        {"page_size": 0},
        {"page_size": 101},
        {"order": "invalid"},
        {"member_type": "invalid"},
        {"active": "invalid"},
    ],
)
def test_membership_list_invalid_params(test_server, params):
    assert (
        test_server.get("/membership/admin/members", params=params).status_code == 422
    )


def test_membership_empty_page_keeps_total(test_server, membership_history):
    response = test_server.get("/membership/admin/members", params={"page": 10})
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 5}


def test_membership_empty_type_filter(test_server, membership_history):
    response = test_server.get(
        "/membership/admin/members", params={"member_type": str(UUID(int=99))}
    )
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_membership_list_requires_manager(test_server, mock_get_session):
    with mock_get_session() as session:
        session.get_one(dbmodel.AuthUser, TEST_USER_ID).permissions = Permissions(
            tier=PermissionTier.moderator
        ).model_dump(mode="json")
        session.commit()
    assert test_server.get("/membership/admin/members").status_code == 401


@pytest.mark.parametrize("overdue", [False, True])
@pytest.mark.parametrize("administrator", [False, True])
def test_deactivate_membership(
    test_server, mock_get_session, mock_member, overdue, administrator
):
    due_date = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
        days=-1 if overdue else 30
    )
    with mock_get_session() as session:
        session.get(dbmodel.Member, mock_member).due_date = due_date
        session.get(dbmodel.AuthUser, TEST_USER_ID).permissions = (
            Permissions(tier=PermissionTier.adminstrator)
            if administrator
            else Permissions(
                children={
                    PermissionCategory.MEMBERSHIP: Permissions(
                        tier=PermissionTier.manager
                    )
                }
            )
        ).model_dump(mode="json")
        session.commit()

    assert test_server.get("/members/me").status_code == 200
    response = test_server.post(f"/membership/member/{mock_member}/deactivate")
    assert response.status_code == 200

    with mock_get_session() as session:
        member = session.get(dbmodel.Member, mock_member)
        assert member.active is False
        assert member.due_date == due_date
        # Deactivation retains the profile rather than deleting membership data
        assert member.profile is not None

    assert test_server.get("/members/me").status_code == 403
    response = test_server.post(f"/membership/member/{mock_member}/deactivate")
    assert response.status_code == 400
    assert response.json()["detail"] == "Not a current member"


@pytest.mark.parametrize(
    "category,tier",
    [
        (PermissionCategory.MEMBERSHIP, PermissionTier.moderator),
        (PermissionCategory.PAYMENT, PermissionTier.manager),
        (PermissionCategory.MEMBERSHIP, None),
    ],
)
def test_deactivate_membership_requires_manager(
    test_server, mock_get_session, mock_member, category, tier
):
    with mock_get_session() as session:
        session.get(dbmodel.AuthUser, TEST_USER_ID).permissions = Permissions(
            children={category: Permissions(tier=tier)}
        ).model_dump(mode="json")
        session.commit()

    response = test_server.post(f"/membership/member/{mock_member}/deactivate")
    assert response.status_code == 401
    with mock_get_session() as session:
        assert session.get(dbmodel.Member, mock_member).active is True


@pytest.fixture
def membership_due_dates(mock_get_session, membership_history, monkeypatch):
    now = datetime.datetime(2026, 11, 1, tzinfo=datetime.timezone.utc)
    monkeypatch.setattr(membership_module, "_now", lambda: now)
    with mock_get_session() as session:
        for member_id, days in enumerate([-1, -2, 0, 1, -3], start=1):
            session.get(dbmodel.Member, member_id).due_date = now + datetime.timedelta(
                days=days
            )
        session.commit()
    return membership_history


@pytest.mark.parametrize(
    "overdue,expected",
    [
        (True, ["sonion", "delta"]),
        (False, ["alpha", "charlie"]),
        (None, ["sonion", "bravo", "alpha", "charlie", "delta"]),
    ],
)
def test_membership_overdue_filter(
    test_server, membership_due_dates, overdue, expected
):
    params = {} if overdue is None else {"overdue": overdue}
    response = test_server.get("/membership/admin/members", params=params)
    assert response.status_code == 200
    assert response.json()["total"] == len(expected)
    assert [member["email"] for member in response.json()["items"]] == [
        f"{name}@example.com" for name in expected
    ]


def test_overdue_filter_combines_existing_filters(test_server, membership_due_dates):
    standard_id, student_id = membership_due_dates
    for params, expected in [
        ({"overdue": True, "member_type": str(standard_id)}, ["sonion"]),
        ({"overdue": True, "member_type": str(student_id)}, []),
        ({"overdue": True, "active": False}, []),
        ({"overdue": False, "active": False}, ["alpha"]),
    ]:
        response = test_server.get("/membership/admin/members", params=params)
        assert response.status_code == 200
        assert response.json()["total"] == len(expected)
        assert [member["email"] for member in response.json()["items"]] == [
            f"{name}@example.com" for name in expected
        ]


@pytest.mark.parametrize("page,expected", [(0, ["delta"]), (1, ["sonion"]), (2, [])])
def test_overdue_filter_paginates_sorted_matches(
    test_server, membership_due_dates, page, expected
):
    response = test_server.get(
        "/membership/admin/members",
        params={
            "overdue": True,
            "sort": "due_date",
            "page_size": 1,
            "page": page,
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert [member["email"] for member in response.json()["items"]] == [
        f"{name}@example.com" for name in expected
    ]


def test_overdue_filter_rejects_invalid_bool(test_server):
    response = test_server.get(
        "/membership/admin/members", params={"overdue": "invalid"}
    )
    assert response.status_code == 422


@pytest.mark.logged_out
def test_deactivate_membership_requires_authentication(test_server, mock_member):
    response = test_server.post(f"/membership/member/{mock_member}/deactivate")
    assert response.status_code == 401


def test_deactivate_missing_membership(test_server):
    response = test_server.post("/membership/member/99999/deactivate")
    assert response.status_code == 400
    assert response.json()["detail"] == "Not a current member"


def test_deactivate_targets_requested_member(
    test_server, mock_get_session, mock_member
):
    with mock_get_session() as session:
        session.add(dbmodel.AuthUser(user_id=1, email="target@example.com"))
        session.add(
            dbmodel.Member(
                user_id=1,
                due_date=datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(days=30),
            )
        )
        session.commit()

    assert test_server.post("/membership/member/1/deactivate").status_code == 200
    with mock_get_session() as session:
        assert session.get(dbmodel.Member, 1).active is False
        assert session.get(dbmodel.Member, mock_member).active is True
