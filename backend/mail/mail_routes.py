from typing import Literal
import typing
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Annotated, Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from auth_module import authorized
from auth_module.model import PermissionTier
from database.mail_providers import GmailAppPasswordMailProvider, GmailOauthMailProvider
from database.model import GoogleOauthGrant, MailSender
from utils import BaseModel
from utils.pagination import Page, PageParams
import database
from database.types import MailProviderType, PermissionCategory
from .model import Email, FailedEmail, RedactedEmail
from . import mail_module
from audit_log.module import AuditLogModule


mail_router = APIRouter(prefix="/mail", tags=["mail"])


class FailedEmailPageParams(PageParams):
    order: Literal["asc", "desc"] = "desc"


@mail_router.get("/failed")
def get_failed_emails(
    params: Annotated[FailedEmailPageParams, Query()],
    _=Depends(authorized([PermissionCategory.MAIL], PermissionTier.manager)),
) -> Page[FailedEmail[RedactedEmail]]:
    """Get a sorted page of failed emails."""
    with database.get_session() as session:
        page = mail_module.get_failed_emails(session, params)
        return Page(items=[email.redact() for email in page.items], total=page.total)


class ReadGmailAppPasswordMailProvider(BaseModel):
    provider_type: Literal[MailProviderType.GMAIL_APP_PASSWORD] = (
        MailProviderType.GMAIL_APP_PASSWORD
    )
    google_username: str

    @staticmethod
    def from_db_model(
        option: GmailAppPasswordMailProvider,
    ) -> ReadGmailAppPasswordMailProvider:
        return ReadGmailAppPasswordMailProvider(
            google_username=option.google_username,
        )


class ReadGmailOauthMailProvider(BaseModel):
    provider_type: Literal[MailProviderType.GMAIL_OAUTH] = MailProviderType.GMAIL_OAUTH
    google_username: str

    @staticmethod
    def from_db_model(
        option: GmailOauthMailProvider,
    ) -> ReadGmailOauthMailProvider:
        return ReadGmailOauthMailProvider(
            google_username=option.google_username,
        )


type ReadMailProvider = ReadGmailAppPasswordMailProvider | ReadGmailOauthMailProvider


class ReadMailSender(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    provider: ReadMailProvider

    @staticmethod
    def from_db_model(option: MailSender) -> ReadMailSender:
        provider: ReadMailProvider
        match option.provider:
            case MailProviderType.GMAIL_APP_PASSWORD:
                assert isinstance(option, GmailAppPasswordMailProvider)
                provider = ReadGmailAppPasswordMailProvider.from_db_model(option)
            case MailProviderType.GMAIL_OAUTH:
                assert isinstance(option, GmailOauthMailProvider)
                provider = ReadGmailOauthMailProvider.from_db_model(option)
            case _:
                typing.assert_never(option.provider)
        return ReadMailSender(
            id=option.id,
            name=option.name,
            description=option.description,
            provider=provider,
        )


@mail_router.get("/senders")
def get_mail_senders(
    _=Depends(authorized([PermissionCategory.MAIL], PermissionTier.manager)),
) -> list[ReadMailSender]:
    with database.get_session() as session:
        return list(map(ReadMailSender.from_db_model, session.query(MailSender)))


class PostGmailAppPasswordMailProvider(BaseModel):
    provider_type: Literal[MailProviderType.GMAIL_APP_PASSWORD] = (
        MailProviderType.GMAIL_APP_PASSWORD
    )
    google_username: str
    app_password: str

    def to_db_model(self, session: Session) -> GmailAppPasswordMailProvider:
        return GmailAppPasswordMailProvider(
            google_username=self.google_username, app_password=self.app_password
        )


class PostGmailOauthMailProvider(BaseModel):
    provider_type: Literal[MailProviderType.GMAIL_OAUTH] = MailProviderType.GMAIL_OAUTH
    google_username: str

    def to_db_model(self, session: Session) -> GmailOauthMailProvider:
        google_oauth_grant = session.get(GoogleOauthGrant, self.google_username)
        if (
            google_oauth_grant is None
            or "https://www.googleapis.com/auth/gmail.send"
            not in google_oauth_grant.scopes
        ):
            raise ValueError(
                "The given user hasn't consented for their account to be used to send emails"
            )
        return GmailOauthMailProvider(google_oauth_grant=google_oauth_grant)


type PostMailProvider = PostGmailAppPasswordMailProvider | PostGmailOauthMailProvider


class PostMailSender(BaseModel):
    name: str
    description: str
    provider: PostMailProvider

    def to_db_model(self, session: Session) -> MailSender:
        record = self.provider.to_db_model(session)
        record.name = self.name
        record.description = self.description
        return record


@mail_router.post("/senders")
def post_mail_sender(
    provider: PostMailSender,
    _=Depends(authorized([PermissionCategory.MAIL], PermissionTier.manager)),
) -> ReadMailSender:
    with database.with_transaction() as session:
        record = provider.to_db_model(session)
        session.add(record)

    AuditLogModule().post_audit(
        PermissionCategory.MAIL, f"Mail sender created named {provider.name}"
    )

    
    return ReadMailSender.from_db_model(record)


class PatchGmailAppPasswordMailProvider(BaseModel):
    provider_type: Literal[MailProviderType.GMAIL_APP_PASSWORD] = (
        MailProviderType.GMAIL_APP_PASSWORD
    )
    google_username: str | None = None
    app_password: str | None = None

    def patch_db_model(self, option: GmailAppPasswordMailProvider):
        option.google_username = self.google_username or option.google_username
        option.app_password = self.app_password or option.app_password


class PatchGmailOauthMailProvider(BaseModel):
    provider_type: Literal[MailProviderType.GMAIL_OAUTH] = MailProviderType.GMAIL_OAUTH
    google_username: str | None = None

    def patch_db_model(self, option: GmailAppPasswordMailProvider):
        # TODO: verify scopes
        option.google_username = self.google_username or option.google_username


type PatchMailProvider = PatchGmailAppPasswordMailProvider | PatchGmailOauthMailProvider


class PatchMailSender(BaseModel):
    name: str | None = None
    description: str | None = None
    provider: PatchMailProvider | None = None


@mail_router.patch("/senders/{sender_id}")
def patch_mail_sender(
    sender_id: uuid.UUID,
    patch: PatchMailSender,
    _=Depends(authorized([PermissionCategory.MAIL], PermissionTier.manager)),
) -> ReadMailSender:
    with database.with_transaction() as session:
        record = session.get(MailSender, sender_id)

        if record is None:
            raise HTTPException(404, "Not found")

        record.name = patch.name or record.name
        record.description = patch.description or record.description
        if patch.provider is not None:
            if patch.provider.provider_type != record.provider:
                raise HTTPException(400, "Can't change mail sender type after creation")
            patch.provider.patch_db_model(
                # Safety: above line ensures the types match.
                record  # type: ignore
            )

        AuditLogModule().post_audit(
            PermissionCategory.MAIL, f"Mail sender updated named {record.name}"
        )

        return ReadMailSender.from_db_model(record)


class TestMailProvider(BaseModel):
    email: str
    provider: PostMailProvider


@mail_router.post("/test_provider")
def test_mail_provider(
    body: TestMailProvider,
    _=Depends(authorized([PermissionCategory.MAIL], PermissionTier.manager)),
):
    test_email = Email(
        recipients=[body.email],
        subject="CKH - Mail Provider Test Email",
        content="If you have received this email, then the mail provider was correctly configured",
    )
    try:
        with database.with_transaction() as session:
            AuditLogModule().post_audit(
                PermissionCategory.MAIL, f"Test email sent to {body.email}"
            )
            mail_module.handle_send_email(
                session, test_email, body.provider.to_db_model(session)
            )
    except Exception as e:
        raise HTTPException(500, str(e))


@mail_router.get("/admin/oauth_users")
def oauth_users(
    _=Depends(authorized([PermissionCategory.MAIL], PermissionTier.manager)),
) -> list[str]:
    with database.get_session() as session:
        return [
            grant.google_username
            for grant in session.query(GoogleOauthGrant)
            if "https://www.googleapis.com/auth/gmail.send" in grant.scopes
        ]
