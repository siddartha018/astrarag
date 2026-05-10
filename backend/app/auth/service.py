"""
Authentication service — handles registration, login, and token generation.
"""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.auth import RegisterRequest, TokenResponse


class AuthService:
    """Handles user authentication and registration."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def register(self, request: RegisterRequest) -> TokenResponse:
        """
        Register a new user.

        If the tenant doesn't exist, creates it and assigns the user as admin.
        If the tenant exists, adds the user as a viewer.

        Raises:
            ValueError: If email already exists.
        """
        # Check if email already exists
        result = await self.db.execute(
            select(User).where(User.email == request.email)
        )
        if result.scalar_one_or_none():
            raise ValueError("Email already registered")

        # Check if tenant exists
        result = await self.db.execute(
            select(Tenant).where(Tenant.name == request.tenant_name)
        )
        tenant = result.scalar_one_or_none()

        if tenant is None:
            # Create new tenant — first user becomes admin
            tenant = Tenant(name=request.tenant_name)
            self.db.add(tenant)
            await self.db.flush()  # Get tenant.id
            role = "admin"
        else:
            role = "viewer"

        # Create user
        user = User(
            tenant_id=tenant.id,
            email=request.email,
            hashed_password=hash_password(request.password),
            full_name=request.full_name,
            role=role,
        )
        self.db.add(user)
        await self.db.flush()  # Get user.id

        # Generate JWT
        token = create_access_token(
            data={
                "sub": str(user.id),
                "tenant_id": str(tenant.id),
                "role": user.role,
                "email": user.email,
            }
        )

        return TokenResponse(
            access_token=token,
            user_id=str(user.id),
            tenant_id=str(tenant.id),
            role=user.role,
            email=user.email,
            full_name=user.full_name,
        )

    async def login(self, email: str, password: str) -> TokenResponse:
        """
        Authenticate user and return JWT token.

        Raises:
            ValueError: If credentials are invalid.
        """
        result = await self.db.execute(
            select(User).where(User.email == email)
        )
        user = result.scalar_one_or_none()

        if user is None or not verify_password(password, user.hashed_password):
            raise ValueError("Invalid email or password")

        # Generate JWT
        token = create_access_token(
            data={
                "sub": str(user.id),
                "tenant_id": str(user.tenant_id),
                "role": user.role,
                "email": user.email,
            }
        )

        return TokenResponse(
            access_token=token,
            user_id=str(user.id),
            tenant_id=str(user.tenant_id),
            role=user.role,
            email=user.email,
            full_name=user.full_name,
        )
