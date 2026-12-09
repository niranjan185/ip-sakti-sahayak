"""User account persistence and authentication service."""

from datetime import datetime, timezone
import logging
import sqlite3
from typing import Any, Dict, Optional, Tuple
import uuid

from backend.app.core.config import get_settings
from backend.app.schemas.auth import AuthenticatedPrincipal, TokenResponse, UserResponse
from backend.app.services.auth.jwt_service import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_token,
    InvalidTokenError,
    TokenExpiredError,
)
from backend.app.services.auth.password import hash_password, verify_password
from backend.app.services.orchestration.persistence import (
    MigrationManager,
    SQLiteWorkflowStateStore,
    get_orchestration_store,
)

logger = logging.getLogger(__name__)


class UserAccountError(Exception):
    """Base exception for account service errors."""
    pass


class UserNotFoundError(UserAccountError):
    """Raised when requested user does not exist."""
    pass


class UserAlreadyExistsError(UserAccountError):
    """Raised when username is already registered."""
    pass


class InvalidCredentialsError(UserAccountError):
    """Raised when authentication credentials do not match."""
    pass


class AccountDisabledError(UserAccountError):
    """Raised when user account is deactivated."""
    pass


class UserAccountService:
    """Manages principal accounts, credentials, and session tokens."""

    def __init__(
        self,
        persistence_store: Optional[SQLiteWorkflowStateStore] = None,
        store: Optional[SQLiteWorkflowStateStore] = None,
    ):
        self.store = persistence_store or store or get_orchestration_store()
        # Ensure migrations are applied
        with self.store.get_connection() as conn:
            MigrationManager.apply_migrations(conn)

    def create_user(
        self,
        username: str,
        plain_password: str,
        full_name: Optional[str] = None,
        role: str = "researcher",
        is_active: bool = True,
    ) -> UserResponse:
        """Create a new user account with hashed credentials."""
        clean_username = username.strip().lower()
        if len(clean_username) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if len(plain_password) < 6:
            raise ValueError("Password must be at least 6 characters.")

        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        pwd_hash = hash_password(plain_password)
        now_iso = datetime.now(timezone.utc).isoformat()

        def _do_create(conn: sqlite3.Connection) -> UserResponse:
            try:
                conn.execute(
                    """
                    INSERT INTO users (
                        user_id, username, password_hash, full_name, role, is_active, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        user_id,
                        clean_username,
                        pwd_hash,
                        full_name,
                        role,
                        1 if is_active else 0,
                        now_iso,
                        now_iso,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise UserAlreadyExistsError(f"Username '{clean_username}' already exists.") from exc

            return UserResponse(
                user_id=user_id,
                username=clean_username,
                full_name=full_name,
                role=role,
                is_active=is_active,
                created_at=now_iso,
            )

        return self.store._execute_write(_do_create)

    def authenticate(self, username: str, plain_password: str) -> Tuple[TokenResponse, AuthenticatedPrincipal]:
        """Verify username & password and issue initial access & refresh token pair."""
        settings = get_settings()
        clean_username = username.strip().lower()

        # Reject demo credentials in production or when demo accounts are disabled
        if clean_username in ("researcher_demo", "admin_demo"):
            if settings.ENVIRONMENT == "production" or not getattr(settings, "ENABLE_DEMO_ACCOUNTS", True):
                logger.warning("Attempted login with demo account '%s' rejected in production/hardened mode", clean_username)
                raise InvalidCredentialsError("Demo accounts are disabled in this environment.")

        with self.store.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM users WHERE username = ?",
                (clean_username,),
            )
            row = cur.fetchone()

        if not row:
            raise InvalidCredentialsError("Invalid username or password.")

        if not row["is_active"]:
            raise AccountDisabledError(f"Account '{clean_username}' is disabled.")

        if not verify_password(plain_password, row["password_hash"]):
            raise InvalidCredentialsError("Invalid username or password.")

        principal = AuthenticatedPrincipal(
            user_id=row["user_id"],
            username=row["username"],
            role=row["role"],
            scopes=["research:read", "research:write"] if row["role"] == "researcher" else ["*"],
        )

        settings = get_settings()
        access_token = create_access_token(principal)
        raw_refresh, token_id, expires_dt = create_refresh_token(principal.user_id)

        # Store hashed refresh token
        self._save_refresh_token(token_id, principal.user_id, raw_refresh, expires_dt)

        response = TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.AUTH_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            refresh_token=raw_refresh,
        )
        return response, principal

    def rotate_refresh_token(self, raw_refresh_token: str) -> TokenResponse:
        """Rotate a refresh token to generate a fresh access and refresh token pair."""
        payload = decode_refresh_token(raw_refresh_token)
        user_id = payload["sub"]
        token_id = payload["jti"]
        provided_hash = hash_token(raw_refresh_token)

        with self.store.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT * FROM refresh_tokens
                WHERE token_id = ? AND user_id = ? AND revoked_at IS NULL
                """,
                (token_id, user_id),
            )
            row = cur.fetchone()
            if not row:
                raise InvalidTokenError("Refresh token not found or already revoked.")

            if row["token_hash"] != provided_hash:
                raise InvalidTokenError("Refresh token mismatch.")

            exp_dt = datetime.fromisoformat(row["expires_at"])
            if exp_dt <= datetime.now(timezone.utc):
                raise TokenExpiredError("Refresh token has expired.")

            # Fetch user to ensure still active
            cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            user_row = cur.fetchone()
            if not user_row or not user_row["is_active"]:
                raise AccountDisabledError("User account is inactive or deleted.")

        # Revoke previous refresh token
        self.revoke_refresh_token(token_id)

        principal = AuthenticatedPrincipal(
            user_id=user_row["user_id"],
            username=user_row["username"],
            role=user_row["role"],
            scopes=["research:read", "research:write"] if user_row["role"] == "researcher" else ["*"],
        )

        settings = get_settings()
        new_access = create_access_token(principal)
        new_raw_refresh, new_token_id, new_expires_dt = create_refresh_token(principal.user_id)
        self._save_refresh_token(new_token_id, principal.user_id, new_raw_refresh, new_expires_dt)

        return TokenResponse(
            access_token=new_access,
            token_type="bearer",
            expires_in=settings.AUTH_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            refresh_token=new_raw_refresh,
        )

    def revoke_refresh_token(self, token_id: str) -> None:
        """Revoke a refresh token immediately."""
        now_iso = datetime.now(timezone.utc).isoformat()

        def _do_revoke(conn: sqlite3.Connection):
            conn.execute(
                "UPDATE refresh_tokens SET revoked_at = ? WHERE token_id = ?",
                (now_iso, token_id),
            )

        self.store._execute_write(_do_revoke)

    def revoke_all_user_tokens(self, user_id: str) -> None:
        """Revoke all active refresh tokens for a user (e.g., on password reset or full logout)."""
        now_iso = datetime.now(timezone.utc).isoformat()

        def _do_revoke_all(conn: sqlite3.Connection):
            conn.execute(
                "UPDATE refresh_tokens SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                (now_iso, user_id),
            )

        self.store._execute_write(_do_revoke_all)

    def get_user_by_id(self, user_id: str) -> Optional[UserResponse]:
        """Fetch user profile by user_id."""
        with self.store.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            if not row:
                return None
            return UserResponse(
                user_id=row["user_id"],
                username=row["username"],
                full_name=row["full_name"],
                role=row["role"],
                is_active=bool(row["is_active"]),
                created_at=row["created_at"],
            )

    def get_user_by_username(self, username: str) -> Optional[UserResponse]:
        """Fetch user profile by username."""
        clean_username = username.strip().lower()
        with self.store.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE username = ?", (clean_username,))
            row = cur.fetchone()
            if not row:
                return None
            return UserResponse(
                user_id=row["user_id"],
                username=row["username"],
                full_name=row["full_name"],
                role=row["role"],
                is_active=bool(row["is_active"]),
                created_at=row["created_at"],
            )

    def _save_refresh_token(self, token_id: str, user_id: str, raw_token: str, expires_dt: datetime) -> None:
        """Persist hashed refresh token record."""
        t_hash = hash_token(raw_token)
        now_iso = datetime.now(timezone.utc).isoformat()

        def _do_save(conn: sqlite3.Connection):
            conn.execute(
                """
                INSERT INTO refresh_tokens (token_id, user_id, token_hash, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (token_id, user_id, t_hash, expires_dt.isoformat(), now_iso),
            )

        self.store._execute_write(_do_save)

    def seed_default_users(self) -> None:
        """Seed initial researcher and admin users if database is empty (non-production only)."""
        settings = get_settings()
        if settings.ENVIRONMENT == "production" or not getattr(settings, "ENABLE_DEMO_ACCOUNTS", True):
            logger.info("Demo account seeding skipped (production or demo accounts disabled).")
            return

        with self.store.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT count(*) FROM users")
            count = cur.fetchone()[0]

        if count == 0:
            logger.info("Database users table empty. Seeding initial accounts...")
            self.create_user(
                username="researcher_demo",
                plain_password="DemoResearcher2026!",
                full_name="Demonstration Researcher",
                role="researcher",
            )
            self.create_user(
                username="admin_demo",
                plain_password="DemoAdmin2026!",
                full_name="System Administrator",
                role="admin",
            )
            logger.info("Default user accounts seeded successfully.")


_account_service_singleton: Optional[UserAccountService] = None


def get_account_service() -> UserAccountService:
    """Singleton factory for UserAccountService."""
    global _account_service_singleton
    if _account_service_singleton is None:
        _account_service_singleton = UserAccountService()
    return _account_service_singleton
