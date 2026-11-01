from __future__ import annotations
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import contains_eager

from auth_module import authorized, user_id
from auth_module.model import PermissionTier
from audit_log.module import AuditLogModule
import database
from membership import membership_module
from database.module_configs import MembershipsConfig
from database.types import PermissionCategory
from database import get_session, model as dbmodel
from .exceptions import (
    AlreadyAMemberError,
    MembershipTypeNotFoundError,
    MembershipTypeOutOfDateError,
    NotACurrentMemberError,
)
from payments.exceptions import CurrencyConversionError
from .model import ReadMemberType, ReadMember
from payments.payment import ReadPayment
from utils import BaseModel
from utils.pagination import Page, PageParams, paginate
from utils.module_config import get_module_config

membership_router = APIRouter(prefix="/membership", tags=["membership"])


class PurchaseMembership(BaseModel):
    application_id: int


@membership_router.post("/purchase")
def purchase_membership(
    body: PurchaseMembership,
    user_id: Annotated[int | None, Depends(user_id)],
) -> ReadPayment:
    if user_id is None:
        raise HTTPException(401, "Unauthorized")

    try:
        with database.with_transaction() as session:
            return ReadPayment.from_payment(
                membership_module.purchase_create_membership(
                    session, body.application_id, user_id
                )
            )
    except AlreadyAMemberError:
        raise HTTPException(400, "Already a member")
    except CurrencyConversionError:
        raise HTTPException(503, "Failed to convert currency")


@membership_router.post("/renew")
def renew_membership(
    user_id: Annotated[int | None, Depends(user_id)],
) -> ReadPayment:
    if user_id is None:
        raise HTTPException(401, "Unauthorized")

    try:
        with database.with_transaction() as session:
            return ReadPayment.from_payment(
                membership_module.purchase_renew_membership(session, user_id)
            )
    except NotACurrentMemberError:
        raise HTTPException(400, "Not a member")
    except MembershipTypeOutOfDateError:
        raise HTTPException(
            400,
            "Your membership type is no longer supported: please reapply for a new membership type",
        )
    except CurrencyConversionError:
        raise HTTPException(503, "Failed to convert currency")


class UpdateMembership(BaseModel):
    application_id: int


@membership_router.post("/update")
def update_membership(
    body: PurchaseMembership,
    user_id: Annotated[int | None, Depends(user_id)],
):
    """Change your membership type"""

    if user_id is None:
        raise HTTPException(401, "Unauthorized")

    try:
        with database.with_transaction() as session:
            membership_module.set_members_type(session, body.application_id, user_id)
    except NotACurrentMemberError:
        raise HTTPException(400, "Not a member")


@membership_router.get("")
def get_membership(
    user_id: Annotated[int | None, Depends(user_id)],
) -> ReadMember | None:
    """View single membership's status, tier and payment info"""

    if user_id is None:
        raise HTTPException(401, "Unauthorized")

    with database.get_session() as session:
        member = membership_module.get_member(session, user_id)

    if not member:
        return None

    return ReadMember.from_db_model(member)


@membership_router.post("/cancel")
def cancel_membership(
    user_id: Annotated[int | None, Depends(user_id)],
):
    """Cancels a membership"""
    if user_id is None:
        raise HTTPException(401, "Unauthorized")

    try:
        with database.with_transaction() as session:
            membership_module.cancel_membership(session, user_id)
    except NotACurrentMemberError:
        raise HTTPException(400, "Not a member")


@membership_router.post("/uncancel")
def uncancel_membership(
    user_id: Annotated[int | None, Depends(user_id)],
):
    """Reinstates a previously cancelled membership (REQ-1.5)."""
    if user_id is None:
        raise HTTPException(401, "Unauthorized")

    try:
        with database.with_transaction() as session:
            membership_module.uncancel_membership(session, user_id)
    except NotACurrentMemberError:
        raise HTTPException(400, "Not a member")


@membership_router.get("/member_type")
def membership_types() -> list[ReadMemberType]:
    with get_session() as session:
        return [
            ReadMemberType.from_db_model(record)
            for record in session.query(dbmodel.MemberType)
        ]


class PostMembershipType(BaseModel):
    name: str
    price: int


@membership_router.post("/member_type")
def create_member_type(
    body: PostMembershipType,
    _=Depends(authorized([PermissionCategory.MEMBERSHIP], PermissionTier.manager)),
) -> ReadMemberType:
    with database.with_transaction() as session:
        return ReadMemberType.from_db_model(
            membership_module.create_member_type(session, body.name, body.price)
        )

    AuditLogModule().post_audit(
        PermissionCategory.MEMBERSHIP,
        f"Member type created named {body.name}, priced at {body.price}",
    )


class PatchMembershipType(BaseModel):
    name: str | None = None
    price: int | None = None


@membership_router.patch("/member_type/{member_type_id}")
def patch_membership_type(
    member_type_id: UUID,
    patch: PatchMembershipType,
    _=Depends(authorized([PermissionCategory.MEMBERSHIP], PermissionTier.manager)),
) -> ReadMemberType:
    try:
        with database.with_transaction() as session:
            return ReadMemberType.from_db_model(
                membership_module.update_member_type(
                    session, member_type_id, name=patch.name, price=patch.price
                )
            )

        AuditLogModule().post_audit(
            PermissionCategory.MEMBERSHIP,
            f"Member type updated for id {member_type_id} named {patch.name}, priced at {patch.price}",
        )
    except MembershipTypeNotFoundError:
        raise HTTPException(404, "Member type not found")


# --- admin ---
@membership_router.post("/member/{member_id}/deactivate")
def deactivate_member(
    member_id: int,
    _=Depends(authorized([PermissionCategory.MEMBERSHIP], PermissionTier.manager)),
):
    """Allow membership managers and administrators to deactivate a member."""
    try:
        with database.with_transaction() as session:
            membership_module.deactivate_member(session, member_id)
    except NotACurrentMemberError:
        raise HTTPException(400, "Not a current member")


class ReadMembershipConfig(BaseModel):
    auto_deactivate: bool
    auto_deactivate_after_days: int


class PatchMembershipConfig(BaseModel):
    auto_deactivate: bool | None = None
    auto_deactivate_after_days: int | None = Field(default=None, ge=0)


@membership_router.get("/config")
def get_membership_config(
    _=Depends(authorized([PermissionCategory.MEMBERSHIP], PermissionTier.manager)),
) -> ReadMembershipConfig:
    # Persist the defaults if this is the first access to membership configuration.
    with database.with_transaction() as session:
        config = get_module_config(session, MembershipsConfig)
        return ReadMembershipConfig.model_validate_sqlalchemy(config)


@membership_router.patch("/config")
def patch_membership_config(
    patch: PatchMembershipConfig,
    _=Depends(authorized([PermissionCategory.MEMBERSHIP], PermissionTier.manager)),
) -> ReadMembershipConfig:
    with database.with_transaction() as session:
        config = get_module_config(session, MembershipsConfig)
        # Check for None so disabling automation and a zero-day grace both work.
        if patch.auto_deactivate is not None:
            config.auto_deactivate = patch.auto_deactivate
        if patch.auto_deactivate_after_days is not None:
            config.auto_deactivate_after_days = patch.auto_deactivate_after_days
        return ReadMembershipConfig.model_validate_sqlalchemy(config)


class MembershipSummary(BaseModel):
    user_id: int
    email: str
    display_name: str
    due_date: datetime
    member_type: str | None
    active: bool
    cancelling: bool


@membership_router.get("/admin/members")
def get_memberships(
    params: Annotated[PageParams, Depends()],
    member_type: UUID | None = None,
    active: bool | None = None,
    overdue: bool | None = None,
    _=Depends(authorized([PermissionCategory.MEMBERSHIP], PermissionTier.manager)),
) -> Page[MembershipSummary]:
    with database.get_session() as session:
        # Query the members table
        stmt = (
            select(dbmodel.Member)
            .join(dbmodel.Member.auth_user)
            .options(contains_eager(dbmodel.Member.auth_user))
        )
        if member_type is not None:
            stmt = stmt.where(dbmodel.Member.member_type_id == member_type)
        if active is not None:
            stmt = stmt.where(dbmodel.Member.active == active)
        if overdue is not None:
            now = membership_module._now()
            # Filter before pagination so total reflects all matching members
            if overdue:
                stmt = stmt.where(dbmodel.Member.active, dbmodel.Member.due_date < now)
            else:
                stmt = stmt.where(dbmodel.Member.due_date >= now)

        # Query the auth_users table
        display_name = func.coalesce(
            func.nullif(dbmodel.AuthUser.name, ""), dbmodel.AuthUser.email
        )
        # Paginate the results
        rows, total = paginate(
            session,
            stmt,
            params,
            {
                "name": display_name,
                "email": dbmodel.AuthUser.email,
                "due_date": dbmodel.Member.due_date,
            },
            "name",
        )
        # Return the page of membership summaries
        return Page(
            items=[
                MembershipSummary(
                    user_id=db_member.user_id,
                    email=db_member.auth_user.email,
                    display_name=db_member.auth_user.name or db_member.auth_user.email,
                    due_date=db_member.due_date,
                    member_type=db_member.member_type.name
                    if db_member.member_type is not None
                    else None,
                    active=db_member.active,
                    cancelling=db_member.cancelling,
                )
                for db_member in rows
            ],
            total=total,
        )
