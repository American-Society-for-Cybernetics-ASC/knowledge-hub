from unittest.mock import MagicMock, patch

from mailing_list.providers.google_workspace_provider import (
    GoogleWorkspaceMailingListProvider,
)
from mailing_list.model import MailingList

from google.auth.transport.requests import Request

from settings import SETTINGS

import pytest


def test_get_mailing_lists_mocked():
    """
    tests retrieving Google groups
    """
    service = GoogleWorkspaceMailingListProvider.from_env()

    mock_google = MagicMock()

    mock_google.groups.return_value.lookup.return_value.execute.return_value = {
        "name": "groups/123456"
    }

    mock_google.groups.return_value.get.return_value.execute.return_value = {
        "name": "groups/123456",
        "groupKey": {
            "id": "group1@gmail.com"
        },
        "displayName": "Test Group 1",
        "description": "testing 1",
    }

    with patch.object(service, "_get_service", return_value=mock_google):
        mailing_list = service.get_by_email("group1@gmail.com")

    assert mailing_list is not None
    assert mailing_list.name == "Test Group 1"
    assert mailing_list.description == "testing 1"
    assert mailing_list.email == "group1@gmail.com"

    print("Successfully retrieved mailing list")

def test_get_members_mocked():
    service = GoogleWorkspaceMailingListProvider.from_env()
    mock_google = MagicMock()

    mailing_list = MailingList(
        name="test group",
        email="testgroup@example.com",
    )

    memberships = (
        mock_google.groups.return_value.memberships.return_value
    )

    memberships.list.return_value.execute.return_value = {
        "memberships": [
            {
                "preferredMemberKey": {"id": "user1@gmail.com"},
                "roles": [{"name": "MEMBER"}],
            },
            {
                "preferredMemberKey": {"id": "user2@gmail.com"},
                "roles": [{"name": "MEMBER"}],
            }
        ]
    }

    with(patch.object(service, "_get_service", return_value=mock_google),
         patch.object(service, "_get_group_name", return_value="groups/123456"),
    ):
        emails = service.get_members(mailing_list)

    assert emails == [
        "user1@gmail.com",
        "user2@gmail.com",
    ]


def test_add_user_mocked():
    """
    test adding a user to a Google group
    """
    service = GoogleWorkspaceMailingListProvider.from_env()

    mock_google = MagicMock()

    mailing_list = MailingList(
        name="Test Group",
        description="Test mailing list",
        email="testgroup@example.com",
    )
    user_email = "testuser@example.com"

    with(
        patch.object(service, "_get_service", return_value=mock_google),
        patch.object(service, "_get_group_name", return_value="groups/123456"),
    ):
        service.add_user(user_email, mailing_list)

    mock_google.groups.return_value.memberships.return_value.create.assert_called_once_with(
        parent="groups/123456",
        body={
            "preferredMemberKey": {
                "id": "testuser@example.com",
            },
            "roles": [
                {
                    "name": "MEMBER"
                }
            ],
        },
    )

    print("\nSuccessfully tested adding a user")


def test_remove_user_mocked():
    """
    test removing a user from a Google group
    """
    service = GoogleWorkspaceMailingListProvider.from_env()
    mock_google = MagicMock()

    mailing_list = MailingList(
        name="Test Group",
        description="Test mailing list",
        email="testgroup@example.com",
    )
    user_email = "testuser@example.com"

    memberships = (
        mock_google.groups.return_value
        .memberships.return_value
    )

    memberships.lookup.return_value.execute.return_value = {
        "name": "groups/123456/memberships/789"
    }

    with(
        patch.object(service, "_get_service", return_value=mock_google),
        patch.object(service, "_get_group_name", return_value="groups/123456"),
    ):
        service.remove_user(user_email, mailing_list)

    memberships.lookup.assert_called_once_with(
        parent="groups/123456",
        memberKey_id="testuser@example.com",
    )

    memberships.delete.assert_called_once_with(name="groups/123456/memberships/789")


    print("\nSuccessfully tested removing a user")


def test_environment_variables():
    """
    verify that all google workspace configuration variables have been successfully loaded
    """
    print("\nChecking Google Workspace configuration")

    config = {
        "VERCEL_OIDC_TOKEN": SETTINGS.vercel_oidc_token,
        "GOOGLE_CLOUD_PROJECT_NUMBER": SETTINGS.google_cloud_project_number,
        "GOOGLE_WORKLOAD_IDENTITY_POOL": SETTINGS.google_workload_identity_pool,
        "GOOGLE_WORKLOAD_IDENTITY_PROVIDER": SETTINGS.google_workload_identity_provider,
        "SERVICE_ACCOUNT_EMAIL": SETTINGS.service_account_email,
    }

    for name, value in config.items():
        print(f"{name}: {'SET' if value else 'NOT SET'}")
        assert value, f"{name} is missing or empty"

    print("All environment variables are set")


def test_credentials():
    """
    verify that Google credentials can be constructed from Vercel OIDC configuration
    """

    service = GoogleWorkspaceMailingListProvider.from_env()
    credentials = service._get_credentials()

    assert credentials is not None

    print("Google credentials created successfully")


def test_credentials_refresh():
    """
    test the Google authentication process which requests
    an access token through Workload Identity Federation and service account impersonation
    """

    service = GoogleWorkspaceMailingListProvider.from_env()
    credentials = service._get_credentials()
    credentials.refresh(Request())

    assert credentials.valid
    assert credentials.token is not None

    print("Google authentication successful")
    print(f"Credentials valid: {credentials.valid}")


def test_google_service_builds():
    """
    verify that the Google Cloud Identity API client can be constructed
    """
    service = GoogleWorkspaceMailingListProvider.from_env()
    google_service = service._get_service()
    assert google_service is not None

    print("\nGoogle Cloud Identity API client created successfully")

@pytest.mark.integration
def test_get_mailing_list_live():
    provider = GoogleWorkspaceMailingListProvider.from_env()

    mailing_list = provider.get_by_email("ckh@asc-cybernetics.org")

    assert mailing_list is not None
    assert mailing_list.email is not None

    print(f"\nSuccessfully retrieved {mailing_list.name} and {mailing_list.email}")

@pytest.mark.integration
def test_get_member_live():
    provider = GoogleWorkspaceMailingListProvider.from_env()

    mailing_list = provider.get_by_email("ckh@asc-cybernetics.org")
    assert mailing_list is not None

    members = provider.get_members(mailing_list)
    assert isinstance(members, list)

    print(f"\nSuccessfully retrieved {len(members)} members")