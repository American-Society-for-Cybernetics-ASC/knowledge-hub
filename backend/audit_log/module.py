from datetime import datetime
from sqlalchemy import select

from audit_log.model import PermissionCategory, AuditLog
from auth_module.model import Permissions, PermissionTier
import database
import database.model as model
from utils.pagination import Page, PageParams, paginate


class AuditLogModule:
    def post_audit(self, category: PermissionCategory, log: str):
        with database.get_session() as session:
            session.add(model.AuditLog(permission_category=category, log=log))
            session.commit()

    def get_audit_logs(
        self,
        categories: list[PermissionCategory],
        params: PageParams,
        before: datetime | None = None,
        after: datetime | None = None,
        search: str | None = None,
    ) -> Page[AuditLog]:
        with database.get_session() as session:
            query = select(model.AuditLog).where(
                model.AuditLog.permission_category.in_(categories)
            )

            if before:
                query = query.where(model.AuditLog.timestamp < before)

            if after:
                query = query.where(model.AuditLog.timestamp > after)

            if search:
                query = query.where(
                    model.AuditLog.log.icontains(search, autoescape=True)
                )

            # Count only permitted logs matching the date and category filters
            rows, total = paginate(
                session,
                query,
                params,
                {
                    "timestamp": model.AuditLog.timestamp,
                    "category": model.AuditLog.permission_category,
                },
                "timestamp",
            )

            return Page(
                items=[
                    AuditLog(
                        id=log.auth_log_id,
                        category=log.permission_category,
                        log=log.log,
                        timestamp=log.timestamp,
                    )
                    for log in rows
                ],
                total=total,
            )

    @staticmethod
    def all_permitted_audit_categories(
        permissions: Permissions,
    ) -> list[PermissionCategory]:
        return [
            category
            for category in PermissionCategory
            if permissions.includes([category], PermissionTier.manager)
        ]
