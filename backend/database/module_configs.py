from abc import abstractmethod
from typing import Literal, Optional, Self
import uuid

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.types import ModuleName
from .model import ModuleConfig, MailSender


class ModuleConfigHelper:
    """Necessary interface for use with :func:`~utils.module_config.get_module_config`"""

    @staticmethod
    @abstractmethod
    def get_module_name() -> ModuleName: ...

    @classmethod
    @abstractmethod
    def default(cls) -> Self: ...


class NotificationsConfig(ModuleConfig, ModuleConfigHelper):
    @staticmethod
    def get_module_name():
        return ModuleName.NOTIFICATIONS

    __mapper_args__ = {
        "polymorphic_identity": get_module_name(),
    }
    __tablename__ = "module_config_" + get_module_name()

    module_name: Mapped[Literal[ModuleName.NOTIFICATIONS]] = mapped_column(
        ForeignKey(ModuleConfig.module_name),
        primary_key=True,
        default=get_module_name(),
    )
    transactional_email_provider_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey(MailSender.id),
        default=None
    )
    transactional_email_provider: Mapped[Optional[MailSender]] = relationship(
        MailSender, foreign_keys=[transactional_email_provider_id]
    )

    promotional_email_provider_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey(MailSender.id),
        default=None
    )
    promotional_email_provider: Mapped[Optional[MailSender]] = relationship(
        MailSender, foreign_keys=[promotional_email_provider_id]
    )

    @classmethod
    def default(cls) -> NotificationsConfig:
        return NotificationsConfig()


class MemberMatchingConfig(ModuleConfig, ModuleConfigHelper):
    @staticmethod
    def get_module_name():
        return ModuleName.MEMBER_MATCHING

    __mapper_args__ = {
        "polymorphic_identity": get_module_name(),
    }
    __tablename__ = "module_config_" + get_module_name()
    __table_args__ = (
        CheckConstraint("dismissal_days >= 0"),
        CheckConstraint("maximum_suggestions >= 1"),
    )

    module_name: Mapped[Literal[ModuleName.MEMBER_MATCHING]] = mapped_column(
        ForeignKey(ModuleConfig.module_name),
        primary_key=True,
        default=get_module_name(),
    )
    dismissal_days: Mapped[int] = mapped_column(default=7)
    maximum_suggestions: Mapped[int] = mapped_column(default=20)

    @classmethod
    def default(cls) -> MemberMatchingConfig:
        return MemberMatchingConfig()


class MembershipsConfig(ModuleConfig, ModuleConfigHelper):
    @staticmethod
    def get_module_name():
        return ModuleName.MEMBERSHIPS

    __mapper_args__ = {
        "polymorphic_identity": get_module_name(),
    }
    __tablename__ = "module_config_" + get_module_name()
    __table_args__ = (CheckConstraint("auto_deactivate_after_days >= 0"),)

    module_name: Mapped[Literal[ModuleName.MEMBERSHIPS]] = mapped_column(
        ForeignKey(ModuleConfig.module_name),
        primary_key=True,
        default=get_module_name(),
    )
    email_provider_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey(MailSender.id), default=None
    )

    email_provider: Mapped[Optional[MailSender]] = relationship(MailSender)
    auto_deactivate: Mapped[bool] = mapped_column(default=True)
    auto_deactivate_after_days: Mapped[int] = mapped_column(default=30)

    @classmethod
    def default(cls) -> MembershipsConfig:
        # Make defaults available before SQLAlchemy inserts the new config row.
        return MembershipsConfig(auto_deactivate=True, auto_deactivate_after_days=30)
