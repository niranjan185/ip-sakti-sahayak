"""Pydantic schemas for Phase 8.2 Authentication, Authorization & Identity Governance."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class UserLoginRequest(BaseModel):
    """User credentials for authentication."""
    username: str = Field(..., min_length=3, max_length=50, description="Unique account username")
    password: str = Field(..., min_length=6, max_length=128, description="Account password")


class TokenResponse(BaseModel):
    """JSON Web Token response payload."""
    access_token: str = Field(..., description="Short-lived signed JWT access token")
    token_type: str = Field(default="bearer", description="Token authorization type")
    expires_in: int = Field(..., description="Access token expiration window in seconds")
    refresh_token: Optional[str] = Field(default=None, description="Opaque refresh token for session continuation")


class RefreshTokenRequest(BaseModel):
    """Refresh token submission for access token rotation."""
    refresh_token: str = Field(..., min_length=16, description="Opaque refresh token")


class UserResponse(BaseModel):
    """Safe user profile response without credential material."""
    user_id: str
    username: str
    full_name: Optional[str] = None
    role: str = "researcher"
    is_active: bool = True
    created_at: str


class CreateUserRequest(BaseModel):
    """Admin request payload for provisioning new user accounts."""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: Optional[str] = None
    role: str = Field(default="researcher", pattern="^(researcher|admin)$")


class AuthenticatedPrincipal(BaseModel):
    """Verified principal identity derived strictly from server-side validated tokens."""
    user_id: str
    username: str
    role: str = "researcher"
    scopes: List[str] = Field(default_factory=list)
