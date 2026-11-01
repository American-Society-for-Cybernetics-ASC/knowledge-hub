from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from datetime import datetime, timedelta, timezone
from jose import jwt
from cryptography.hazmat.primitives import serialization

import pyotp
import re

from audit_log.module import AuditLogModule
from database.module_configs import NotificationsConfig
from utils.module_config import get_module_config
from database.types import PermissionCategory
import database
from database import model
from settings import SETTINGS
import os
import secrets
from mail import mail_module
from mail.model import Email
from sqlalchemy import false, update as sql_update

ph = PasswordHasher()


# OWASP - aligned password policy
_PASSWORD_MIN_LEN = 8
_PASSWORD_RE = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-=\[\]{};\'\":\\|,.<>\/?`~]).{8,}$"
)


class AuthModule:
    def _get_fernet(self) -> Fernet:
        """Returns a Fernet instance using the key from settings"""
        return Fernet(SETTINGS.fernet_key.encode())

    def _get_private_key(self):
        """Loads the RSA private key from settings for JWT signing"""
        key_data = SETTINGS.secret_key.strip()

        # Add PEM framing if not present during testing
        if not key_data.startswith("-----"):
            key_data = f"-----BEGIN RSA PRIVATE KEY-----\n{key_data}\n-----END RSA PRIVATE KEY-----"

        return serialization.load_pem_private_key(key_data.encode(), password=None)

    def _get_public_key_pem(self) -> str:
        private_key = self._get_private_key()
        public_key = private_key.public_key()
        return public_key.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode()

    def _validate_password(self, password: str) -> None:
        """
        Enforces OWASP password policy

        Requirements:
        - Minimum 8 characters
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one digit
        - At least one special character

        Raises ValueError with a descriptive message on failure.
        """
        if len(password) < _PASSWORD_MIN_LEN:
            raise ValueError(
                f"Password must be at least {_PASSWORD_MIN_LEN} characters long."
            )
        if not re.search(r"[A-Z]", password):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", password):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not re.search(r"\d", password):
            raise ValueError("Password must contain at least one number.")
        if not re.search(r"[!@#$%^&*()_+\-=\[\]{};\'\":\\|,.<>\/?`~]", password):
            raise ValueError("Password must contain at least one special character.")

    def _make_jwt(self, user: model.AuthUser, remember_me: bool = False) -> str:
        """
        Issues a signed RS256 JWT for the given user.

        If remember_me is True, the token is valid for up to 30 days. Otherwise the standard jwt_expiry_minutes setting is used.
        """
        if remember_me:
            expiry = datetime.now(timezone.utc) + timedelta(days=30)
        else:
            expiry = datetime.now(timezone.utc) + timedelta(
                minutes=SETTINGS.jwt_expiry_minutes
            )

        payload = {
            "sub": str(user.user_id),
            "email": user.email,
            "iss": SETTINGS.jwt_issuer,
            "exp": expiry,
        }
        return jwt.encode(payload, self._get_private_key(), algorithm="RS256")

    def register(self, email: str, password: str, display_name: str) -> str:
        """
        Registers a new user account.

        1. Checks email is not already taken
        2. Hashes password with Argon2id
        3. Generates unique TOTP secret
        4. Encrypts TOTP secret with Fernet
        5. Saves user to database
        6. Returns QR code URI for authenticator app

        Raises ValueError if email already exists.
        """
        self._validate_password(password)

        with database.get_session() as session:
            # Check if email already exists
            existing = (
                session.query(model.AuthUser)
                .filter(model.AuthUser.email == email)
                .first()
            )

            if existing:
                raise ValueError("Email already registered")

            # Hash the password using Argon2id
            hashed_password = ph.hash(password)

            # Generate unique TOTP secret
            totp_secret = pyotp.random_base32()

            # Encrypt TOTP secret before storing
            f = self._get_fernet()
            encrypted_secret = f.encrypt(totp_secret.encode()).decode()

            # Create new user
            new_user = model.AuthUser(
                name=display_name,
                email=email,
                hash_password=hashed_password,
                totp_secret=encrypted_secret,
                totp_enabled=False,
            )

            session.add(new_user)
            session.commit()
            session.refresh(new_user)

            AuditLogModule().post_audit(
                PermissionCategory.AUTH, f"An account was registered for {email}"
            )

            # Generate QR code URI for authenticator app
            totp = pyotp.TOTP(totp_secret)
            qr_uri = totp.provisioning_uri(name=email, issuer_name="CKH ASC")

            self.send_verification_email(new_user.user_id, email)

            return qr_uri

    def get_totp_setup(self, email: str) -> str:
        """
        Returns the QR code URI for a user to set up TOTP.

        """
        with database.get_session() as session:
            user = (
                session.query(model.AuthUser)
                .filter(model.AuthUser.email == email)
                .first()
            )

        if not user:
            raise ValueError("User not found")

        # Decrypt TOTP secret
        f = self._get_fernet()
        decrypted_secret = f.decrypt(user.totp_secret.encode()).decode()

        # Generate QR code URI
        totp = pyotp.TOTP(decrypted_secret)
        qr_uri = totp.provisioning_uri(name=email, issuer_name="CKH ASC")

        return qr_uri

    def confirm_totp(self, email: str, code: str) -> bool:
        """
        Confirms the user has scanned the QR code correctly.
        Verifies the 6-digit code and sets totp_enabled to True.

        Raises ValueError if user not found or code is invalid.
        """
        with database.get_session() as session:
            user = (
                session.query(model.AuthUser)
                .filter(model.AuthUser.email == email)
                .first()
            )

            if not user:
                raise ValueError("User not found")

            # Decrypt TOTP secret
            f = self._get_fernet()
            decrypted_secret = f.decrypt(user.totp_secret.encode()).decode()

            # Verify the code
            totp = pyotp.TOTP(decrypted_secret)
            if not totp.verify(code):
                raise ValueError("Invalid TOTP code")

            # Mark TOTP as enabled
            user.totp_enabled = True
            session.commit()

            AuditLogModule().post_audit(
                PermissionCategory.AUTH,
                f"Two-factor authentication was enabled for {email}",
            )

            return True

    def login(self, email: str, password: str, remember_me: bool = False) -> dict:
        """
        First step of login - verifies email and password.

        1. Finds user by email
        2. Checks account lock status
        3. Verifies password with Argon2id
        4. Handles failed attempt counting and lockout
        5. Returns a challenge token on success

        Raises ValueError with appropriate message on failure.
        """
        with database.get_session() as session:
            user = (
                session.query(model.AuthUser)
                .filter(model.AuthUser.email == email)
                .first()
            )

            # Return generic message to prevent user enumeration
            if not user:
                raise ValueError("Invalid email or password")

            # Check permanent admin lock
            if user.admin_locked:
                raise ValueError("Account locked. Please contact an administrator.")

            # Check if email verified
            if not user.email_verified:
                raise ValueError(
                    "Please verify your email address before logging in. Check your inbox."
                )

            # Check temporary lockout
            if user.locked_until and user.locked_until > datetime.now(timezone.utc):
                raise ValueError("Account temporarily locked. Please try again later.")

            # Verify password
            try:
                ph.verify(user.hash_password, password)
            except VerifyMismatchError:
                # Increment failed attempts
                user.failed_attempt = (user.failed_attempt or 0) + 1

                # After 3 failures - temporary lockout
                if user.failed_attempt >= 3:
                    user.locked_until = datetime.now(timezone.utc) + timedelta(
                        minutes=10
                    )

                    AuditLogModule().post_audit(
                        PermissionCategory.AUTH,
                        f"Temporarily locked {user.email} due to {user.failed_attempt} failed logins",
                    )

                # After 6 total failures - permanent lock
                if user.failed_attempt >= 6:
                    user.admin_locked = True
                    user.locked_until = None

                    AuditLogModule().post_audit(
                        PermissionCategory.AUTH,
                        f"Permanently locked {user.email} due to {user.failed_attempt} failed logins",
                    )

                session.commit()
                raise ValueError("Invalid email or password")

            # Password correct - reset failed attempts
            user.failed_attempt = 0
            user.locked_until = None
            session.commit()

            # JWT issual if user has not enabled TOTP
            if not user.totp_enabled:
                token = self._make_jwt(user, remember_me)
                return {
                    "challenge_token": None,
                    "token": token,
                    "remember_me": remember_me,
                }
            # Return challenge token
            return {
                "challenge_token": f"challenge:{user.user_id}",
                "token": None,
                "remember_me": remember_me,
            }

    def verify_otp(
        self, email: str, code: str, challenge_token: str, remember_me: bool = False
    ) -> str:
        """
        Second step of login - verifies TOTP code and issues JWT.

        1. Finds user by email
        2. Decrypts stored TOTP secret
        3. Verifies the 6-digit code
        4. Updates last_login timestamp
        5. Issue JWT Token

        Raises ValueError if user not found or code invalid.
        """
        with database.get_session() as session:
            user = (
                session.query(model.AuthUser)
                .filter(model.AuthUser.email == email)
                .first()
            )

            if not user:
                raise ValueError("User not found")

            # Validate the challenge token
            expected_token = f"challenge:{user.user_id}"
            if challenge_token != expected_token:
                raise ValueError("Invalid challenge token")

            # Decrypt TOTP secret
            f = self._get_fernet()
            decrypted_secret = f.decrypt(user.totp_secret.encode()).decode()

            # Verify TOTP code
            totp = pyotp.TOTP(decrypted_secret)
            if not totp.verify(code):
                raise ValueError("Invalid TOTP code")

            # Update last login
            user.last_login = datetime.now(timezone.utc)
            session.commit()

            return self._make_jwt(user, remember_me=remember_me)

    def change_password(
        self, user_id: int, current_password: str, new_password: str
    ) -> None:
        """
        Changes the user's password.

        1. Find user by user_id
        2. Verifies current password
        3. Hashes and saves new password
        """

        with database.get_session() as session:
            user = session.get(model.AuthUser, user_id)

            if not user or not user.hash_password:
                raise ValueError("User not found")

            try:
                ph.verify(user.hash_password, current_password)
            except VerifyMismatchError:
                raise ValueError("Current password is incorrect")

            self._validate_password(new_password)
            user.hash_password = ph.hash(new_password)
            session.commit()

        AuditLogModule().post_audit(
            PermissionCategory.AUTH, f"Password was changed for {user.email}"
        )

    def change_email(self, user_id: int, new_email: str) -> None:
        """
        Changes the user's email address.

        1. Checks new email is not already taken
        2. Updates the email
        """

        with database.get_session() as session:
            existing = (
                session.query(model.AuthUser)
                .filter(model.AuthUser.email == new_email)
                .first()
            )

            if existing:
                raise ValueError("Email already in use")

            user = session.get(model.AuthUser, user_id)
            if not user:
                raise ValueError("User not found")

            old_email = user.email
            user.email = new_email
            session.commit()

        AuditLogModule().post_audit(
            PermissionCategory.AUTH, f"Email changed from {old_email} to {new_email}"
        )

    def disable_totp(self, user_id: int) -> None:
        """
        Disables two-factor authentication for the user.
        """
        with database.get_session() as session:
            user = session.get(model.AuthUser, user_id)

            if not user:
                raise ValueError("User not found")

            user.totp_enabled = False
            session.commit()

        AuditLogModule().post_audit(
            PermissionCategory.AUTH,
            f"Two-factor authentication was disabled for {user.email}",
        )

    def forgot_password(self, email: str) -> None:
        """
        Generates a password reset token and sends a reset email.
        """
        with database.get_session() as session:
            user = (
                session.query(model.AuthUser)
                .filter(model.AuthUser.email == email)
                .first()
            )
            if not user:
                return

            # Invalidate any existing unused tokens for this user
            session.execute(
                sql_update(model.PasswordResetToken)
                .where(model.PasswordResetToken.user_id == user.user_id)
                .where(model.PasswordResetToken.used == false())
                .values(used=True)
            )

            token = secrets.token_urlsafe(48)
            reset_token = model.PasswordResetToken(
                user_id=user.user_id,
                token=token,
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                used=False,
            )
            session.add(reset_token)
            session.commit()

            frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
            reset_link = f"{frontend_url}/auth/reset-password?token={token}"

            reset_email = Email(
                recipients=[email],
                subject="Reset your password",
                content=(
                    f"Hi,\n\n"
                    f"You requested a password reset for your account.\n\n"
                    f"{reset_link}\n\n"
                    f"If you did not request this, you can safely ignore this email."
                ),
            )

            provider = get_module_config(
                session, NotificationsConfig
            ).transactional_email_provider
            if provider is None:
                if SETTINGS.local_deployment:
                    print(
                        f"[DEV] No mail sender configured. Reset link for {email}: {reset_link}"
                    )

            mail_module.send_mail(session, reset_email, provider)
            session.commit()

    def reset_password(self, token: str, new_password: str) -> None:
        """
        Resets the user's password using a valid reset token.
        """
        with database.get_session() as session:
            reset_token = (
                session.query(model.PasswordResetToken)
                .filter(model.PasswordResetToken.token == token)
                .first()
            )

            if not reset_token:
                raise ValueError("Invalid or expired reset token")
            if reset_token.used:
                raise ValueError("Reset token has already been used")
            if reset_token.expires_at < datetime.now(timezone.utc):
                raise ValueError("Reset token has expired")

            user = session.get(model.AuthUser, reset_token.user_id)
            if not user:
                raise ValueError("User not found")

            self._validate_password(new_password)
            user.hash_password = ph.hash(new_password)
            reset_token.used = True
            session.commit()

            AuditLogModule().post_audit(
                PermissionCategory.AUTH,
                f"Password reset completed for {user.email}",
            )

    def send_verification_email(self, user_id: int, email: str) -> None:
        """
        Generates an email verification token and sends a verification email.
        """
        with database.get_session() as session:
            token = secrets.token_urlsafe(48)
            verification_token = model.EmailVerificationToken(
                user_id=user_id,
                token=token,
                expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
            )
            session.add(verification_token)
            session.commit()

            frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
            verify_link = f"{frontend_url}/auth/verify-email?token={token}"

            provider = get_module_config(
                session, NotificationsConfig
            ).transactional_email_provider
            if provider is None:
                if SETTINGS.local_deployment:
                    print(
                        f"[DEV] No mail sender configured. Verify link for {email}: {verify_link}"
                    )

            verify_email = Email(
                recipients=[email],
                subject="Verify your email address",
                content=(
                    f"Hi,\n\n"
                    f"Please verify your email address by clicking the link below:\n\n"
                    f"{verify_link}\n\n"
                    f"This link expires in 24 hours.\n\n"
                    f"If you did not create an account, you can safely ignore this email."
                ),
            )
            mail_module.send_mail(session, verify_email, provider)

    def verify_email(self, token: str) -> None:
        """
        Verifies a user's email address using the provided token.
        """
        with database.get_session() as session:
            verification_token = (
                session.query(model.EmailVerificationToken)
                .filter(model.EmailVerificationToken.token == token)
                .first()
            )

            if not verification_token:
                raise ValueError("Invalid or expired verification token")
            if verification_token.expires_at < datetime.now(timezone.utc):
                raise ValueError("Verification token has expired")

            user = session.get(model.AuthUser, verification_token.user_id)
            if not user:
                raise ValueError("User not found")

            user.email_verified = True
            session.delete(verification_token)
            session.commit()

            AuditLogModule().post_audit(
                PermissionCategory.AUTH,
                f"Email verified for {user.email}",
            )
