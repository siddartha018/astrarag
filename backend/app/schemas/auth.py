"""Pydantic schemas for authentication endpoints."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


# --- Authentication Schemas ---


class RegisterRequest(BaseModel):
    """Request body for user registration."""
    tenant_name: str = Field(..., min_length=2, max_length=255, description="Organization name")
    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=8, max_length=128, description="Password (min 8 chars)")
    full_name: Optional[str] = Field(None, max_length=255, description="User's full name")


class LoginRequest(BaseModel):
    """Request body for login."""
    email: str
    password: str


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    user_id: str
    tenant_id: str
    role: str
    email: str
    full_name: Optional[str] = None


class UserResponse(BaseModel):
    """Public user information."""
    id: UUID
    email: str
    full_name: Optional[str] = None
    role: str
    tenant_id: UUID
    created_at: datetime

    model_config = {"from_attributes": True}
