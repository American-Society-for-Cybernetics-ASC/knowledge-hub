from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from auth_module import Permissions, PermissionTier
from database import model
from database.module_configs import MembershipsConfig
from database.types import CronJobType, PermissionCategory
from membership import membership_module
from tests.conftest import TEST_USER_ID
from utils.module_config import get_module_config


def test_membership_config_defaults(test_server):
    response = test_server.get("/membership/config")

    assert response.status_code == 200
    assert response.json() == {
        "auto_deactivate": True,
        "auto_deactivate_after_days": 30,
    }


def test_membership_config_patch_preserves_other_settings(test_server):
    response = test_server.patch("/membership/config", json={"auto_deactivate": False})
    assert response.status_code == 200
    assert response.json()["auto_deactivate_after_days"] == 30

    response = test_server.patch(
        "/membership/config", json={"auto_deactivate_after_days": 0}
    )
    assert response.status_code == 200
    assert response.json() == {
        "auto_deactivate": False,
        "auto_deactivate_after_days": 0,
    }
    assert test_server.get("/membership/config").json() == response.json()
    assert test_server.patch("/membership/config", json={}).json() == response.json()

    response = test_server.patch("/membership/config", json={"auto_deactivate": True})
    assert response.status_code == 200
    assert response.json()["auto_deactivate"] is True


@pytest.mark.parametrize("method", ["GET", "PATCH"])
@pytest.mark.parametrize("allowed", [False, True])
def test_membership_config_requires_membership_manager(
    test_server, mock_get_session, method, allowed
):
    with mock_get_session() as session:
        session.get(model.AuthUser, TEST_USER_ID).permissions = Permissions(
            children={
                PermissionCategory.MEMBERSHIP: Permissions(
                    tier=PermissionTier.manager if allowed else PermissionTier.moderator
                )
            }
        ).model_dump(mode="json")
        session.commit()

    response = test_server.request(
        method, "/membership/config", **({"json": {}} if method == "PATCH" else {})
    )
    assert response.status_code == (200 if allowed else 401)


@pytest.mark.logged_out
@pytest.mark.parametrize("method", ["GET", "PATCH"])
def test_membership_config_requires_authentication(test_server, method):
    response = test_server.request(
        method, "/membership/config", **({"json": {}} if method == "PATCH" else {})
    )
    assert response.status_code == 401


def test_membership_config_rejects_negative_grace_period(test_server):
    response = test_server.patch(
        "/membership/config", json={"auto_deactivate_after_days": -1}
    )
    assert response.status_code == 422


def test_membership_config_database_rejects_negative_grace_period(mock_get_session):
    with mock_get_session() as session:
        config = get_module_config(session, MembershipsConfig)
        config.auto_deactivate_after_days = -1
        with pytest.raises(IntegrityError):
            session.commit()


@pytest.mark.parametrize(
    "enabled,grace_days", [(True, 30), (True, 7), (True, 0), (False, 30)]
)
def test_deactivate_overdue_memberships(
    mock_get_session, monkeypatch, enabled, grace_days
):
    now = datetime(2026, 10, 31, tzinfo=timezone.utc)
    monkeypatch.setattr(membership_module, "_now", lambda: now)
    cutoff = now - timedelta(days=grace_days)
    cases = [
        (cutoff - timedelta(seconds=1), True, False),
        (cutoff, True, False),
        (cutoff + timedelta(seconds=1), True, False),
        (now + timedelta(days=1), True, False),
        (cutoff - timedelta(days=1), False, False),
        (cutoff - timedelta(days=1), True, True),
    ]
    with mock_get_session() as session:
        config = get_module_config(session, MembershipsConfig)
        config.auto_deactivate = enabled
        config.auto_deactivate_after_days = grace_days
        for index, (due_date, active, cancelling) in enumerate(cases, start=1):
            session.add(
                model.AuthUser(user_id=index, email=f"member{index}@example.com")
            )
            session.add(
                model.Member(
                    user_id=index,
                    due_date=due_date,
                    active=active,
                    cancelling=cancelling,
                )
            )
        session.commit()

    with mock_get_session() as session:
        membership_module.deactivate_overdue_memberships(session)
        session.commit()

    with mock_get_session() as session:
        for index, (due_date, active, cancelling) in enumerate(cases, start=1):
            member = session.get(model.Member, index)
            expected = active and not (enabled and due_date < cutoff)
            assert member.active is expected
            assert member.due_date == due_date
            assert member.cancelling is cancelling


def test_cron_deactivates_members_using_default_config(
    test_server, mock_get_session, monkeypatch
):
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(membership_module, "_now", lambda: now)
    with mock_get_session() as session:
        session.add(
            model.Member(user_id=TEST_USER_ID, due_date=now - timedelta(days=31))
        )
        session.commit()

    assert test_server.get("/cron").status_code == 200

    with mock_get_session() as session:
        assert session.get(model.Member, TEST_USER_ID).active is False
        assert session.get(model.CronJob, CronJobType.DEACTIVATE_OVERDUE) is not None
        
    assert test_server.get("/members/me").status_code == 403


def test_disabled_expiry_config_keeps_overdue_members_active(
    test_server, mock_get_session
):
    assert (
        test_server.patch(
            "/membership/config", json={"auto_deactivate": False}
        ).status_code
        == 200
    )
    with mock_get_session() as session:
        session.add(
            model.Member(
                user_id=TEST_USER_ID,
                due_date=datetime.now(timezone.utc) - timedelta(days=365),
            )
        )
        session.commit()

    assert test_server.get("/cron").status_code == 200
    with mock_get_session() as session:
        assert session.get(model.Member, TEST_USER_ID).active is True
