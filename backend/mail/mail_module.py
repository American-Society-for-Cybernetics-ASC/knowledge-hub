import typing

import googleapiclient.discovery
from sqlalchemy import select
from sqlalchemy.orm import Session
import google.oauth2.credentials
import googleapiclient

import smtplib
import base64

from settings import SETTINGS
from database.mail_providers import GmailAppPasswordMailProvider, GmailOauthMailProvider
from database.types import MailProviderType
from mail.model import Email, FailedEmail
from database import model
from utils.pagination import Page, PageParams, paginate


def get_failed_emails(session: Session, params: PageParams) -> Page[FailedEmail[Email]]:
    """Get a date sorted page of emails that have failed to send."""
    rows, total = paginate(
        session,
        select(model.FailedEmailTable),
        params,
        {"last_sent": model.FailedEmailTable.last_sent},
        "last_sent",
    )
    return Page(
        items=[FailedEmail[Email].model_validate_sqlalchemy(row) for row in rows],
        total=total,
    )


def send_mail(session: Session, mail: Email, provider: model.MailSender | None):
    """Attempt to send an email. Adds it to :class:`~database.model.FailedEmailTable` on failure"""
    if not provider:
        fail_mail(session, mail, "No email provider configured")
        return

    error = None
    try:
        handle_send_email(session, mail, provider)
    except Exception as e:
        error = str(e)

    # Failed to send: add it to the failed email table.
    if error:
        fail_mail(session, mail, error)


def fail_mail(session: Session, mail: Email, error: str):
    with session.begin_nested():
        session.add(
            model.FailedEmailTable(email=mail.model_dump(mode="json"), error=error)
        )


def handle_send_email(session: Session, mail: Email, provider: model.MailSender):
    match provider.provider:
        case MailProviderType.GMAIL_APP_PASSWORD:
            assert isinstance(provider, GmailAppPasswordMailProvider)
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp_server:
                smtp_server.login(provider.google_username, provider.app_password)
                smtp_server.send_message(
                    mail.into_py_email(sender=provider.google_username)
                )
        case MailProviderType.GMAIL_OAUTH:
            assert isinstance(provider, GmailOauthMailProvider)
            grant = provider.google_oauth_grant
            credentials = google.oauth2.credentials.Credentials(
                refresh_token=grant.refresh_token,
                scopes=grant.scopes,
                token=grant.token,
                client_id=SETTINGS.google_oauth_client_id,
                client_secret=SETTINGS.google_oauth_client_secret,
                token_uri="https://oauth2.googleapis.com/token",
            )

            service = googleapiclient.discovery.build(
                "gmail", "v1", credentials=credentials
            )
            message = mail.into_py_email(provider.google_username)
            encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
            create_message = {"raw": encoded_message}
            (
                service.users()
                .messages()
                .send(userId="me", body=create_message)
                .execute()
            )

            # In case access got refreshed
            with session.begin_nested():
                grant.refresh_token = credentials.refresh_token
                grant.token = credentials.token
                grant.scopes = credentials.granted_scopes
        case _:
            typing.assert_never(provider.provider)
