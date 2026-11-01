from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Response
import database
from database import model

from utils import BaseModel
from utils.pagination import Page, PageParams, paginate
from . import AuthModule, user_id, permissions, authorized
from auth_module.model import Permissions, PermissionTier
from database.types import PermissionCategory
from typing import Optional
from sqlalchemy import select


auth_router = APIRouter(prefix="/auth", tags=["auth"])

# Cookie valid time for "Remember ME" sessions (In seconds)
_REMEMBER_ME_MAX_AGE = 30 * 24 * 60 * 60


# Request schemas


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: str


class LoginRequest(BaseModel):
    email: str
    password: str
    remember_me: bool = False


class VerifyOTPRequest(BaseModel):
    email: str
    code: str
    challenge_token: str
    remember_me: bool = False


class ConfirmTOTPRequest(BaseModel):
    email: str
    code: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class ChangeEmailRequest(BaseModel):
    new_email: str


class GrantPermissionRequest(BaseModel):
    tier: PermissionTier
    category: Optional[PermissionCategory] = None


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class VerifyEmailRequest(BaseModel):
    token: str


# Response schemas


class RegisterResponse(BaseModel):
    qr_uri: str
    message: str


class LoginResponse(BaseModel):
    challenge_token: str | None
    message: str


class CurrentUserResponse(BaseModel):
    user_id: int
    email: str
    name: str | None
    totp_enabled: bool
    tier: str | None = None


class EmailVerifiedResponse(BaseModel):
    verified: bool


# Endpoints


@auth_router.post("/register")
def register(
    req: RegisterRequest,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> RegisterResponse:
    """
    Register a new user account by issuing a QR code URI for the user to scan with their authenticator app.
    """
    try:
        qr_uri = module.register(
            email=req.email,
            password=req.password,
            display_name=req.display_name,
        )
        return RegisterResponse(
            qr_uri=qr_uri,
            message="Registration successful. Please scan the QR code with your authenticator app.",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@auth_router.post("/confirm-totp")
def confirm_totp(
    req: ConfirmTOTPRequest,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """
    Confirm the user has scanned the QR code correctly.
    """
    try:
        module.confirm_totp(email=req.email, code=req.code)
        return {"message": "TOTP confirmed successfully. You can now log in."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@auth_router.get("/totp-setup")
def get_totp_setup(
    email: str,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> RegisterResponse:
    """
    Returns the QR code URI for a user who wants to set up TOTP later.
    """
    try:
        qr_uri = module.get_totp_setup(email=email)
        return RegisterResponse(
            qr_uri=qr_uri, message="Scan this QR code with your authenticator app."
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@auth_router.post("/login")
def login(
    req: LoginRequest,
    response: Response,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> LoginResponse:
    """
    First step of login - verify email and password.
    Returns a challenge token to be used in the verify-otp step.
    """
    try:
        result = module.login(
            email=req.email,
            password=req.password,
            remember_me=req.remember_me,
        )
        if not result["challenge_token"]:
            cookie_kwargs: dict = dict(
                key="access_token",
                value=result["token"],
                httponly=True,
                secure=True,
                samesite="strict",
            )
            if result.get("remember_me"):
                cookie_kwargs["max_age"] = _REMEMBER_ME_MAX_AGE
            response.set_cookie(**cookie_kwargs)
        return LoginResponse(
            challenge_token=result["challenge_token"],
            message="Login successful."
            if not result["challenge_token"]
            else "Password verified. Please enter your authenticator code.",
        )
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


@auth_router.post("/verify-otp")
def verify_otp(
    req: VerifyOTPRequest,
    response: Response,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """
    Second step of login - verify TOTP code.
    Will be issuing a RS256 signed JWT stored in HttpOnly cookie upon success.
    """
    try:
        token = module.verify_otp(
            email=req.email,
            code=req.code,
            challenge_token=req.challenge_token,
            remember_me=req.remember_me,
        )
        cookie_kwargs: dict = dict(
            key="access_token",
            value=token,
            httponly=True,
            secure=True,
            samesite="strict",
        )
        if req.remember_me:
            cookie_kwargs["max_age"] = _REMEMBER_ME_MAX_AGE
        response.set_cookie(**cookie_kwargs)
        return {"message": "Login successful."}
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


@auth_router.get("/public-key")
def get_public_key(
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """
    Returns the RSA public key for JWT verification
    """
    return {"public_key": module._get_public_key_pem()}


@auth_router.get("/me")
def get_current_user(
    current_user_id: Annotated[int | None, Depends(user_id)],
) -> CurrentUserResponse | None:
    """
    Returns the current authenticated user's details.
    Reads user_id from JWT cookie automatically.
    """
    if current_user_id is None:
        return None

    with database.get_session() as session:
        user = session.get(model.AuthUser, current_user_id)

        if not user:
            return None

        tier = None
        if user.permissions:
            perms = Permissions.model_validate(user.permissions)
            if perms.tier:
                tier = perms.tier.value

        return CurrentUserResponse(
            user_id=user.user_id,
            email=user.email,
            name=user.name,
            totp_enabled=user.totp_enabled,
            tier=tier,
        )


@auth_router.post("/change-password")
def change_password(
    req: ChangePasswordRequest,
    current_user_id: Annotated[int | None, Depends(user_id)],
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """Change the authenticated user's password."""
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        module.change_password(
            user_id=current_user_id,
            current_password=req.current_password,
            new_password=req.new_password,
        )
        return {"message": "Password updated successfully."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@auth_router.post("/change-email")
def change_email(
    req: ChangeEmailRequest,
    current_user_id: Annotated[int | None, Depends(user_id)],
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """Change the authenticated user's email address."""
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        module.change_email(
            user_id=current_user_id,
            new_email=req.new_email,
        )
        return {"message": "Email updated successfully."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@auth_router.post("/disable-totp")
def disable_totp(
    current_user_id: Annotated[int | None, Depends(user_id)],
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """Disable two-factor authentication for the authenticated user."""
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        module.disable_totp(user_id=current_user_id)
        return {"message": "Two-factor authentication disabled."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@auth_router.get("/users")
def list_users(
    params: Annotated[PageParams, Depends()],
    tier: PermissionTier | None = None,
    _=Depends(authorized(["auth"], PermissionTier.manager)),
) -> Page[dict]:
    """Page users and their permission tiers. Requires manager or above."""
    with database.get_session() as session:
        stmt = select(model.AuthUser)
        # Filter by tier if provided
        if tier is not None:
            stmt = stmt.where(
                model.AuthUser.permissions["tier"].as_string() == tier.value
            )

        # Order by name for consistent pagination
        users, total = paginate(
            session,
            stmt,
            params,
            {"name": model.AuthUser.name, "email": model.AuthUser.email},
            "name",
        )
        return Page(
            items=[
                {
                    "user_id": u.user_id,
                    "email": u.email,
                    "name": u.name,
                    "tier": Permissions.model_validate(u.permissions).tier.value  # type: ignore
                    if u.permissions and Permissions.model_validate(u.permissions).tier
                    else None,
                    "children": {
                        k: {"tier": v.tier.value if v.tier else None}
                        for k, v in Permissions.model_validate(
                            u.permissions
                        ).children.items()
                    }
                    if u.permissions
                    else {},
                }
                for u in users
            ],
            total=total,
        )


@auth_router.post("/users/{target_user_id}/permissions")
def grant_permission(
    target_user_id: int,
    req: GrantPermissionRequest,
    current_user_id: Annotated[int | None, Depends(user_id)],
    current_permissions: Annotated[Permissions, Depends(permissions)],
) -> dict:
    """Grant a permission tier to a user."""
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    # Validate the tier being granted
    if req.category:
        # Granting category specific permissions.
        if not current_permissions.includes(
            [req.category.value], PermissionTier.manager
        ):
            raise HTTPException(
                status_code=403,
                detail=f"You do not have manager permissions for {req.category.value}",
            )
        if req.tier == PermissionTier.adminstrator and not current_permissions.includes(
            [req.category.value], PermissionTier.adminstrator
        ):
            raise HTTPException(
                status_code=403,
                detail="Cannot grant administrator in a category you are not administrator of",
            )
    else:
        # Granting global permissions
        if req.tier == PermissionTier.adminstrator:
            if not current_permissions.includes([], PermissionTier.adminstrator):
                raise HTTPException(
                    status_code=403,
                    detail="Only administrators can grant administrator permissions",
                )
        elif req.tier == PermissionTier.manager or req.tier == PermissionTier.moderator:
            if not current_permissions.includes([], PermissionTier.manager):
                raise HTTPException(
                    status_code=403,
                    detail="Only managers or administrators can grant moderator permissions",
                )

    with database.get_session() as session:
        user = session.get(model.AuthUser, target_user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Prevent changing permissions of a higher-tier user
        if user.permissions and not req.category:
            target_perms = Permissions.model_validate(user.permissions)
            if (
                target_perms.tier == PermissionTier.adminstrator
                and req.tier != PermissionTier.adminstrator
            ):
                raise HTTPException(
                    status_code=403, detail="Cannot demote an administrator"
                )

        current_perms = (
            Permissions.model_validate(user.permissions)
            if user.permissions
            else Permissions()
        )

        if req.category:
            # Set permissions for specific categories
            children = dict(current_perms.children)
            # TODO: don't wipe subpermissions
            children[req.category.value] = Permissions(tier=req.tier)
            new_perms = Permissions(tier=current_perms.tier, children=children)
        else:
            # Set global tier
            new_perms = Permissions(
                tier=req.tier, children=dict(current_perms.children)
            )

        user.permissions = new_perms.model_dump(mode="json")
        session.commit()

    return {"message": f"Permission {req.tier} granted successfully."}


@auth_router.post("/logout")
def logout(response: Response) -> dict:
    """
    logs out the current user by clearing the JWT cookie.
    """
    response.delete_cookie(
        key="access_token",
        httponly=True,
        secure=True,
        samesite="strict",
    )
    return {"message": "Logged out successfully."}


@auth_router.delete("/me")
def delete_account(
    current_user_id: Annotated[int | None, Depends(user_id)],
    response: Response,
) -> dict:
    """Delete the authenticated user's account and all associated data"""
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    with database.get_session() as session:
        user = session.get(model.AuthUser, current_user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Delete member-related data first
        member = session.scalars(
            select(model.Member).where(model.Member.user_id == current_user_id)
        ).first()
        if member:
            session.delete(member)

        # Delete notifications
        notifications = session.scalars(
            select(model.Notification).where(
                model.Notification.user_id == current_user_id
            )
        ).all()
        for n in notifications:
            session.delete(n)

        # Delete membership applications
        applications = session.scalars(
            select(model.MembershipApplication).where(
                model.MembershipApplication.user_id == current_user_id
            )
        ).all()
        for a in applications:
            session.delete(a)

        # Finally delete the user
        session.delete(user)
        session.commit()

    response.delete_cookie(
        key="access_token", httponly=True, secure=True, samesite="strict"
    )
    return {"message": "Account deleted successfully."}


@auth_router.post("/forgot-password")
def forgot_password(
    req: ForgotPasswordRequest,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """Sends a reset email if the email is registered."""
    module.forgot_password(email=req.email)
    return {"message": "If the email is registered, a reset link has been sent."}


@auth_router.post("/reset-password")
def reset_password(
    req: ResetPasswordRequest,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """Resets password using a valid token."""
    try:
        module.reset_password(token=req.token, new_password=req.new_password)
        return {"message": "Password reset successfully. You can now log in."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@auth_router.post("/verify-email")
def verify_email(
    req: VerifyEmailRequest,
    module: Annotated[AuthModule, Depends(AuthModule)],
) -> dict:
    """Verifies a user's email address using a token sent to their inbox."""
    try:
        module.verify_email(token=req.token)
        return {"message": "Email verified successfully. You can now log in."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@auth_router.get("/email-verified")
def check_email_verified(email: str) -> EmailVerifiedResponse:
    """Check if the user's email has been verified."""
    with database.get_session() as session:
        user = (
            session.query(model.AuthUser).filter(model.AuthUser.email == email).first()
        )
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return EmailVerifiedResponse(verified=user.email_verified)
