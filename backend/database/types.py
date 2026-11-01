from datetime import timezone
from enum import Enum

from sqlalchemy import ARRAY, DateTime, String, TypeDecorator


class TransactionStatus(str, Enum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class PermissionCategory(str, Enum):
    MAIL = "mail"
    PAYMENT = "payment"
    AUTH = "auth"
    MEMBERSHIP = "membership"
    MAILING_LISTS = "mailing_lists"
    NOTIFICATIONS = "notifications"


class ApplicationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    REVISION_REQUIRED = "revision_required"
    OUTDATED = "outdated"


class Currency(str, Enum):
    USD = "usd"
    AUD = "aud"
    NZD = "nzd"
    EUR = "eur"
    GBP = "gbp"
    CAD = "cad"


class ProductType(str, Enum):
    DONATION = "donation"
    CREATE_MEMBERSHIP = "create_membership"
    RENEW_MEMBERSHIP = "renew_membership"


class MailProviderType(str, Enum):
    GMAIL_APP_PASSWORD = "gmail_app_password"
    GMAIL_OAUTH = "gmail_oauth"


class PaymentProviderType(str, Enum):
    STRIPE = "stripe"
    MOCK = "mock"


class ModuleName(str, Enum):
    NOTIFICATIONS = "notifications"
    MEMBER_MATCHING = "member_matching"
    MEMBERSHIPS = "memberships"


class DuesEmailStep(str, Enum):
    NONE = "none"
    ANNOUNCED = "announced"
    OVERDUE = "overdue"
    OVERDUE_REMINDER = "overdue_reminder"


class CronJobType(str, Enum):
    DUES_REMINDERS = "dues_reminders"
    DEACTIVATE_OVERDUE = "deactivate_overdue"


class TZDateTime(TypeDecorator):
    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            if not value.tzinfo or value.tzinfo.utcoffset(value) is None:
                raise TypeError("tzinfo is required")
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            value = value.replace(tzinfo=timezone.utc)
        return value


class StringArray(TypeDecorator):
    """Helper class that falls back to `;;` delimiter when not using Postgres"""

    impl = String
    cache_ok = True
    _default_type = String

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(ARRAY(String))
        else:
            return dialect.type_descriptor(self._default_type)

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value
        else:
            return ";;".join(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value
        else:
            return value.split(";;")
