"""JWT generation, signing, and strict verification services."""

from datetime import datetime, timedelta, timezone
import hashlib
import logging
from typing import Any, Dict, Optional, Tuple
import uuid

import jwt

from backend.app.core.config import get_settings
from backend.app.schemas.auth import AuthenticatedPrincipal

logger = logging.getLogger(__name__)


class AuthTokenError(Exception):
    """Base exception for authentication token errors."""
    pass


class TokenExpiredError(AuthTokenError):
    """Raised when a token has expired."""
    pass


class InvalidTokenError(AuthTokenError):
    """Raised when token signature, issuer, audience or structure is invalid."""
    pass


def hash_token(token: str) -> str:
    """Compute deterministic SHA-256 hash of a token for non-plaintext storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    principal: AuthenticatedPrincipal,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a short-lived signed JWT access token with strict claims."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.AUTH_ACCESS_TOKEN_EXPIRE_MINUTES)
    expire_dt = now + delta

    payload = {
        "sub": principal.user_id,
        "username": principal.username,
        "role": principal.role,
        "scopes": principal.scopes,
        "type": "access",
        "iss": settings.AUTH_ISSUER,
        "aud": settings.AUTH_AUDIENCE,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expire_dt.timestamp()),
        "jti": f"atk-{uuid.uuid4().hex}",
    }

    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token


def create_refresh_token(
    user_id: str,
    expires_delta: Optional[timedelta] = None,
) -> Tuple[str, str, datetime]:
    """Create an opaque signed refresh token. Returns (raw_token, token_id, expires_at)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(days=settings.AUTH_REFRESH_TOKEN_EXPIRE_DAYS)
    expire_dt = now + delta
    token_id = f"rtk-{uuid.uuid4().hex}"

    payload = {
        "sub": user_id,
        "jti": token_id,
        "type": "refresh",
        "iss": settings.AUTH_ISSUER,
        "aud": settings.AUTH_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(expire_dt.timestamp()),
    }

    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, token_id, expire_dt


def decode_access_token(token: str) -> Dict[str, Any]:
    """Strictly decode and validate a signed JWT access token.
    
    Validates:
    - Signature
    - Expiration (exp)
    - Not Before (nbf)
    - Issuer (iss)
    - Audience (aud)
    - Token Type ('access')
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.AUTH_ISSUER,
            audience=settings.AUTH_AUDIENCE,
            options={
                "require": ["exp", "iat", "sub", "iss", "aud"],
                "verify_exp": True,
                "verify_iat": True,
                "verify_nbf": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
        if payload.get("type") != "access":
            raise InvalidTokenError(f"Invalid token type: expected 'access', got '{payload.get('type')}'")
        return payload

    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError("Access token has expired.") from exc
    except jwt.InvalidIssuerError as exc:
        raise InvalidTokenError("Invalid token issuer.") from exc
    except jwt.InvalidAudienceError as exc:
        raise InvalidTokenError("Invalid token audience.") from exc
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError(f"Invalid token: {exc}") from exc


def decode_refresh_token(token: str) -> Dict[str, Any]:
    """Strictly decode and validate a signed JWT refresh token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.AUTH_ISSUER,
            audience=settings.AUTH_AUDIENCE,
            options={
                "require": ["exp", "iat", "sub", "jti", "iss", "aud"],
                "verify_exp": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
        if payload.get("type") != "refresh":
            raise InvalidTokenError("Invalid token type for refresh token.")
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError("Refresh token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError(f"Invalid refresh token: {exc}") from exc

