import uuid

from database.model import GoogleOauthGrant, MailSender
from database.types import MailProviderType

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship


class GmailAppPasswordMailProvider(MailSender):
    _IDENTITY = MailProviderType.GMAIL_APP_PASSWORD
    __tablename__ = "mail_provider_" + _IDENTITY

    id: Mapped[uuid.UUID] = mapped_column(ForeignKey(MailSender.id), primary_key=True)
    google_username: Mapped[str]
    app_password: Mapped[str]

    __mapper_args__ = {
        "polymorphic_identity": _IDENTITY,
    }


class GmailOauthMailProvider(MailSender):
    _IDENTITY = MailProviderType.GMAIL_OAUTH
    __tablename__ = "mail_provider_" + _IDENTITY

    id: Mapped[uuid.UUID] = mapped_column(ForeignKey(MailSender.id), primary_key=True)
    google_username: Mapped[str] = mapped_column(
        ForeignKey(GoogleOauthGrant.google_username)
    )

    google_oauth_grant: Mapped[GoogleOauthGrant] = relationship(
        GoogleOauthGrant, foreign_keys=[google_username]
    )

    __mapper_args__ = {
        "polymorphic_identity": _IDENTITY,
    }
