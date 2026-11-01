import os
import tempfile

from google.auth import identity_pool
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from mailing_list.model import MailingList
from settings import SETTINGS
from .interface import MailingListProviderInterface


SCOPES = [
    "https://www.googleapis.com/auth/cloud-identity.groups",
]


class GoogleWorkspaceConfigurationError(RuntimeError):
    """Raised when Google Workspace API is called without valid configuration"""


class GoogleWorkspaceMailingListProvider(MailingListProviderInterface):
    """
    Google Workspace implementation of MailingListInterface
    """

    @classmethod
    def from_env(cls) -> "GoogleWorkspaceMailingListProvider":
        """Create a Google Workspace service from environment variables"""
        return cls()

    def _get_credentials(self):
        """Gets Google credentials using Vercel OIDC token"""
        vercel_token = SETTINGS.vercel_oidc_token
        project_number = SETTINGS.google_cloud_project_number
        pool_id = SETTINGS.google_workload_identity_pool
        provider_id = SETTINGS.google_workload_identity_provider
        service_account_email = SETTINGS.service_account_email

        missing = []

        if not vercel_token:
            missing.append("VERCEL_OIDC_TOKEN")

        if not project_number:
            missing.append("GOOGLE_CLOUD_PROJECT_NUMBER")

        if not pool_id:
            missing.append("GOOGLE_WORKLOAD_IDENTITY_POOL")

        if not provider_id:
            missing.append("GOOGLE_WORKLOAD_IDENTITY_PROVIDER")

        if not service_account_email:
            missing.append("SERVICE_ACCOUNT_EMAIL")

        if missing:
            raise GoogleWorkspaceConfigurationError(
                "Missing Google Workspace Configuration: " + ", ".join(missing)
            )

        audience = (
            f"//iam.googleapis.com/projects/{project_number}"
            f"/locations/global/workloadIdentityPools/{pool_id}"
            f"/providers/{provider_id}"
        )

        token_file = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)

        try:
            token_file.write(vercel_token)
            token_file.close()

            credentials = identity_pool.Credentials.from_info(
                {
                    "type": "external_account",
                    "audience": audience,
                    "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
                    "token_url": "https://sts.googleapis.com/v1/token",
                    "service_account_impersonation_url": (
                        f"https://iamcredentials.googleapis.com/v1/projects/-"
                        f"/serviceAccounts/{service_account_email}:generateAccessToken"
                    ),
                    "credential_source": {
                        "file": token_file.name,
                    },
                }
            )

            return credentials.with_scopes(SCOPES)

        except Exception:
            if os.path.exists(token_file.name):
                os.unlink(token_file.name)
            raise

    def _get_service(self):
        """Return an authenticated Google Admin Directory API client"""

        credentials = self._get_credentials()

        return build(
            "cloudidentity", "v1", credentials=credentials, cache_discovery=False
        )

    def get_by_email(self, email: str) -> MailingList | None:
        """Get all Google Workspace Groups as MailingLists"""
        try:
            service = self._get_service()

            group_name = self._get_group_name(service, email)

            group = (
                service.groups()
                .get(name=group_name)
                .execute()
            )

            group_email = (
                group.get("groupKey", {}).get("id")
                or email
            )

            return MailingList(
                name=group.get("displayName") or group_email,
                description=group.get("description"),
                email=group_email,
            )

        except HttpError as e:
            if e.resp.status == 404:
                return None

            raise GoogleWorkspaceConfigurationError(
                f"failed to retrieve Google Workspace group {email}: {e}"
            ) from e

    def get_members(self, mailing_list: MailingList) -> list[str]:
        if mailing_list.email is None:
            raise ValueError("Mariling list does not have an email")

        try:
            service = self._get_service()

            group_name = self._get_group_name(service, mailing_list.email)

            emails: list[str] = []
            page_token = None

            while True:
                response = (
                    service.groups().memberships().list(
                        parent=group_name,
                        pageToken=page_token,
                    ).execute()
                )

                for membership in response.get("memberships", []):
                    email = (
                        membership.get("preferredMemberKey", {}).get("id")
                    )

                    if email:
                        emails.append(email)

                page_token = response.get("nextPageToken")

                if not page_token:
                    break

            return emails

        except HttpError as e:
            raise GoogleWorkspaceConfigurationError(
                f"failed to retrieve members of {mailing_list.email}: {e}"
            ) from e
        
    def add_user(self, email: str, mailing_list: MailingList) -> None:
        """Add a user to a Google Workspace Group"""
        if mailing_list.email is None:
            raise ValueError("Mailing list does not have an email address")

        try:
            service = self._get_service()

            group_name = self._get_group_name(
                service,
                mailing_list.email,
            )

            membership = {
                "preferredMemberKey": {
                    "id": email,
                },
                "roles": [
                    {
                        "name": "MEMBER",
                    }
                ],
            }
            (
                service.groups()
                .memberships()
                .create(
                    parent=group_name,
                    body=membership,
                )
                .execute()
            )

        except HttpError as e:
            raise GoogleWorkspaceConfigurationError(
                f"Failed to add {email} to {mailing_list.email}: {e}"
            ) from e

    def remove_user(self, email: str, mailing_list: MailingList) -> None:
        """Remove a user from a Google Workspace Group"""
        if mailing_list.email is None:
            raise ValueError("Mailing list does not have an email address")

        try:
            service = self._get_service()

            group_name = self._get_group_name(
                service,
                mailing_list.email,
            )

            membership = (
                service.groups()
                .memberships()
                .lookup(
                    parent=group_name,
                    memberKey_id=email,
                )
                .execute()
            )

            membership_name = membership["name"]

            (
                service.groups()
                .memberships()
                .delete(
                    name=membership_name,
                )
                .execute()
            )
        except HttpError as e:
            raise GoogleWorkspaceConfigurationError(
                f"failed to remove {email} from {mailing_list.email}: {e}"
            ) from e

    def _get_group_name(self, service, email: str) -> str:
        response = (
            service.groups()
            .lookup(groupKey_id=email)
            .execute()
        )
        return response["name"]


