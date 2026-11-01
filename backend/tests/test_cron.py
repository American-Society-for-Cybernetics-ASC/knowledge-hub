import datetime
from typing import Iterable

import pytest

from database.types import CronJobType
from database.model import CronJob
from cron import cron_module
from settings import SETTINGS


class MockData:
    calls: list[CronJobType] = []


def test_disabled_cron_job_is_not_executed(test_server, monkeypatch, mock_cron_job):
    mock_cron_job.calls = []
    with monkeypatch.context() as m:
        m.setattr(cron_module, "handle_get_cron_job_enabled", lambda job: False)

        assert test_server.get("/cron").status_code == 200
    assert mock_cron_job.calls == []


def test_job_not_due_does_not_block_later_job(
    test_server, mock_get_session, monkeypatch, mock_cron_job
):
    now = datetime.datetime.now(datetime.timezone.utc)
    mock_cron_job.calls = []
    with mock_get_session() as session:
        session.add(CronJob(job_type=CronJobType.DUES_REMINDERS, last_executed=now))
        session.commit()

    # Restore these overrides before the fixture restores its own cron handlers.
    with monkeypatch.context() as m:
        m.setattr(cron_module, "_now", lambda: now)
        m.setattr(cron_module, "_job_list", lambda: list(CronJobType))
        assert test_server.get("/cron").status_code == 200
    assert mock_cron_job.calls == [CronJobType.DEACTIVATE_OVERDUE]


@pytest.fixture()
def mock_cron_job(monkeypatch):
    data = MockData()

    def mock_job_list() -> Iterable[str]:
        return [CronJobType.DUES_REMINDERS]

    def mock_period(_job_type: CronJobType):
        return datetime.timedelta(days=1)

    def mock_enabled(job_type: CronJobType):
        return True

    def mock_run(session, job_type: CronJobType):
        data.calls.append(job_type)
        return

    with monkeypatch.context() as m:
        m.setattr("cron.cron_module._job_list", mock_job_list)
        m.setattr("cron.cron_module.handle_get_cron_job_period", mock_period)
        m.setattr("cron.cron_module.handle_get_cron_job_enabled", mock_enabled)
        m.setattr("cron.cron_module.handle_run_cron_job", mock_run)
        yield data


def test_require_auth_in_prod(test_server, monkeypatch):
    with monkeypatch.context() as m:
        # The Cron endpoint doesn't check authentication locally
        m.setattr(SETTINGS, "local_deployment", False)

        response = test_server.get("cron")
        assert response.status_code == 401


def test_check_auth_in_prod(test_server, monkeypatch):
    with monkeypatch.context() as m:
        # The Cron endpoint doesn't check authentication locally
        m.setattr(SETTINGS, "local_deployment", False)

        response = test_server.get(
            "cron", headers={"authorization": "Bearer wrong_secret"}
        )
        assert response.status_code == 401

        response = test_server.get(
            "cron", headers={"authorization": f"Bearer {SETTINGS.cron_secret}"}
        )
        assert response.status_code == 200


def test_execute_cron(test_server, monkeypatch, mock_cron_job):
    # Call job
    r = test_server.get("cron")
    assert r.status_code == 200
    assert len(mock_cron_job.calls) == 1

    # Don't call job again before the period expires
    r = test_server.get("cron")
    assert r.status_code == 200
    assert len(mock_cron_job.calls) == 1

    # Call again in 12 hours
    with monkeypatch.context() as m:
        m.setattr(
            "cron.cron_module._now",
            lambda: (
                datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(hours=12)
            ),
        )

        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_cron_job.calls) == 1

    # Call again in 23 hours
    # (Vercel doesn't promise precise cron jobs to hobby plans, so we DO want this to count as a day!)
    with monkeypatch.context() as m:
        m.setattr(
            "cron.cron_module._now",
            lambda: (
                datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(hours=23)
            ),
        )

        r = test_server.get("cron")
        assert r.status_code == 200
        assert len(mock_cron_job.calls) == 2
