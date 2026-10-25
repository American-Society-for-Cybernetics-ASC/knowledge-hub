from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from audit_log.module import AuditLogModule
from audit_log.model import AuditLog, PermissionCategory
from auth_module import PermissionTier, Permissions, permissions


audit_router = APIRouter(prefix="/audit_log", tags=["auditlog"])


@audit_router.get("")
def get_logs(
    module: Annotated[AuditLogModule, Depends(AuditLogModule)],
    permissions: Annotated[Permissions, Depends(permissions)],
    after: datetime | None = None,
    before: datetime | None = None,
    categories: list[PermissionCategory] | None = Query(None, alias="category"),
    search: str | None = None
) -> list[AuditLog]:
    """
    Get all logs, filtered by time, category, and a search term
    """
    # Verify permissions
    if categories is not None:
        for category in categories:
            if not permissions.includes([category], PermissionTier.manager):
                raise HTTPException(401, "Unauthorized")
    else:
        categories = module.all_permitted_audit_categories(permissions)

    if after is not None and after.tzinfo is None:
        raise HTTPException(400, "Expected time zone for 'after'")

    if before is not None and before.tzinfo is None:
        raise HTTPException(400, "Expected time zone for 'before'")

    return module.get_audit_logs(categories=categories, before=before, after=after, search=search)

@audit_router.get("/categories")
def get_categories(
    permissions: Annotated[Permissions, Depends(permissions)],
) -> list[PermissionCategory]:
    """
    Get all categories the caller is permitted to view audit logs for
    """
    return AuditLogModule.all_permitted_audit_categories(permissions)
