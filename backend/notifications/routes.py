from typing import Annotated, Literal
import uuid
from fastapi import APIRouter, Depends, HTTPException

from auth_module import authorized, user_id
from auth_module.model import PermissionTier
from database.types import PermissionCategory
from utils.module_config import get_module_config
import database
from database.module_configs import NotificationsConfig
from utils import BaseModel
from utils.pagination import Page, PageParams
from . import NotificationsModule
from audit_log.module import AuditLogModule


notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])


class NotificationResponse(BaseModel):
    notification_id: int
    user_id: int
    subject: str
    message: str
    read: bool


class NotificationPageParams(PageParams):
    order: Literal["asc", "desc"] = "desc"


@notifications_router.get("/")
def get_notifications(
    module: Annotated[NotificationsModule, Depends(NotificationsModule)],
    user_id: Annotated[int, Depends(user_id)],
    params: Annotated[NotificationPageParams, Depends()],
    unread_only: bool = False,
) -> Page[NotificationResponse]:
    """
    Returns notifications for a user
    """
    notifications, total = module.get_notifications(
        user_id=user_id, params=params, unread_only=unread_only
    )
    return Page(
        items=[
            NotificationResponse.model_validate_sqlalchemy(n) for n in notifications
        ],
        total=total,
    )


@notifications_router.patch("/{notification_id}/read")
def mark_as_read(
    notification_id: int,
    module: Annotated[NotificationsModule, Depends(NotificationsModule)],
) -> dict:
    """
    Marks a notification as read
    """
    success = module.mark_as_read(notification_id=notification_id)
    if not success:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return {"message": "Notification marked as read."}


class ReadNotificationConfig(BaseModel):
    transactional_email_provider_id: uuid.UUID | Literal[""]
    promotional_email_provider_id: uuid.UUID | Literal[""]

    @staticmethod
    def from_db_model(config: NotificationsConfig) -> ReadNotificationConfig:
        return ReadNotificationConfig(
            transactional_email_provider_id=""
            if config.transactional_email_provider_id is None
            else config.transactional_email_provider_id,
            promotional_email_provider_id=""
            if config.promotional_email_provider_id is None
            else config.promotional_email_provider_id,
        )


@notifications_router.get("/config")
def get_notification_config(
    _=Depends(authorized([PermissionCategory.NOTIFICATIONS], PermissionTier.manager)),
):
    with database.with_transaction() as session:
        config = get_module_config(session, NotificationsConfig)
        return ReadNotificationConfig.from_db_model(config)


class PatchNotificationConfig(BaseModel):
    transactional_email_provider_id: uuid.UUID | Literal[""] | None = None
    promotional_email_provider_id: uuid.UUID | Literal[""] | None = None


@notifications_router.patch("/config")
def patch_notification_config(
    patch: PatchNotificationConfig,
) -> ReadNotificationConfig:
    with database.with_transaction() as session:
        config = get_module_config(session, NotificationsConfig)

        if patch.transactional_email_provider_id == "":
            config.transactional_email_provider_id = None
        elif patch.transactional_email_provider_id is not None:
            config.transactional_email_provider_id = (
                patch.transactional_email_provider_id
            )

        if patch.promotional_email_provider_id == "":
            config.promotional_email_provider_id = None
        elif patch.promotional_email_provider_id is not None:
            config.promotional_email_provider_id = patch.promotional_email_provider_id

        AuditLogModule().post_audit(
            PermissionCategory.NOTIFICATIONS, "Notification email provider updated"
        )

        return ReadNotificationConfig.from_db_model(config)
