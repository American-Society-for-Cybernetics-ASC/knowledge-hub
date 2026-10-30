from sqlalchemy import false, select

import database
from database import model
from mail import mail_module
from mail.model import Email
from utils import BaseModel
from utils.pagination import PageParams, paginate


class NotificationData(BaseModel):
    user_id: int
    subject: str
    message: str


class NotificationsModule:
    # Haven't set default=None for email_provider: not sending an email is explicit
    def create_notification(
        self, notification: NotificationData, email_provider: model.MailSender | None
    ):
        """
        Create a notification, sending an email if a provider is provided
        """
        with database.get_session() as session:
            new_notification = model.Notification(
                user_id=notification.user_id,
                subject=notification.subject,
                message=notification.message,
                read=False,
            )
            session.add(new_notification)
            session.commit()

        if email_provider:
            user = session.get(model.AuthUser, notification.user_id)
            if user:
                mail = Email(
                    recipients=[user.email],
                    subject=f"CKH Notification: {notification.subject}",
                    content=notification.message,
                )
                with session.begin_nested():
                    mail_module.send_mail(session, mail, email_provider)

    def get_notifications(
        self,
        user_id: int,
        params: PageParams,
        unread_only: bool = False,
    ) -> tuple[list[model.Notification], int]:
        """Return a sorted page and filtered total for a user's notifications."""
        with database.get_session() as session:
            query = select(model.Notification).where(
                model.Notification.user_id == user_id
            )

            if unread_only:
                query = query.where(model.Notification.read == false())

            return paginate(
                session,
                query,
                params,
                {"created_at": model.Notification.created_at},
                "created_at",
            )

    def mark_as_read(self, notification_id: int) -> bool:
        """
        Modify the status of the notification for a particular user
        """
        with database.get_session() as session:
            notification = session.get(model.Notification, notification_id)

            if not notification:
                return False

            notification.read = True
            session.commit()

        return True
