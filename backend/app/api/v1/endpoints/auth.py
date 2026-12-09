"""Authentication and identity endpoints for IP-SAKTI Sahayak."""

import logging
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.deps import get_current_principal, require_admin
from backend.app.schemas.auth import (
    AuthenticatedPrincipal,
    CreateUserRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserLoginRequest,
    UserResponse,
)
from backend.app.services.auth.account_service import (
    AccountDisabledError,
    InvalidCredentialsError,
    get_account_service,
)
from backend.app.services.auth.jwt_service import (
    InvalidTokenError,
    TokenExpiredError,
    decode_refresh_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLoginRequest):
    """Authenticate with username and password to obtain JWT access & refresh tokens."""
    account_svc = get_account_service()
    try:
        token_resp, _ = account_svc.authenticate(
            username=credentials.username,
            plain_password=credentials.password,
        )
        return token_resp
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except AccountDisabledError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is disabled",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest):
    """Rotate an active refresh token to obtain a fresh access & refresh token pair."""
    account_svc = get_account_service()
    try:
        new_token_resp = account_svc.rotate_refresh_token(payload.refresh_token)
        return new_token_resp
    except TokenExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        ) from exc
    except (InvalidTokenError, AccountDisabledError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid refresh token: {exc}",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        ) from exc


@router.post("/logout", response_model=Dict[str, str])
def logout(payload: RefreshTokenRequest):
    """Revoke a refresh token on user sign-out."""
    account_svc = get_account_service()
    try:
        token_payload = decode_refresh_token(payload.refresh_token)
        token_id = token_payload.get("jti")
        if token_id:
            account_svc.revoke_refresh_token(token_id)
    except Exception as exc:
        logger.debug("Logout token revocation notice: %s", exc)
    return {"status": "ok", "message": "Successfully logged out"}


@router.get("/me", response_model=UserResponse)
def get_current_user_profile(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
):
    """Retrieve identity profile of the currently authenticated principal."""
    account_svc = get_account_service()
    user = account_svc.get_user_by_id(principal.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found")
    return user


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def provision_user(
    body: CreateUserRequest,
    _: AuthenticatedPrincipal = Depends(require_admin),
):
    """Provision a new user account. Strictly restricted to administrators."""
    account_svc = get_account_service()
    try:
        new_user = account_svc.create_user(
            username=body.username,
            plain_password=body.password,
            full_name=body.full_name,
            role=body.role,
        )
        return new_user
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
