"""Authentication service: signup, login, and environment-driven admin seeding."""

import logging
from typing import Tuple

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User

logger = logging.getLogger(__name__)


async def signup_fan(
    db: AsyncSession,
    email: str,
    password: str,
    name: str,
) -> Tuple[str, User]:
    """Register a new user. Always assigns role='fan' regardless of input."""
    normalized_email = email.strip().lower()
    cleaned_name = name.strip()

    user = User(
        name=cleaned_name,
        email=normalized_email,
        password_hash=hash_password(password),
        role="fan",  # Server-enforced; users can never self-assign admin
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ValueError("An account with this email already exists.")
    await db.refresh(user)

    token = create_access_token(user.id, user.email, user.role)
    return token, user


async def login_user(db: AsyncSession, email: str, password: str) -> Tuple[str, User]:
    """Authenticate an existing user and return a JWT token."""
    normalized_email = email.strip().lower()
    result = await db.execute(select(User).where(User.email == normalized_email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        raise PermissionError("Invalid email or password.")

    token = create_access_token(user.id, user.email, user.role)
    return token, user


async def seed_admin_user(db: AsyncSession) -> None:
    """Ensure the demonstration admin account from environment variables exists."""
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        return
    normalized_email = settings.ADMIN_EMAIL.strip().lower()
    result = await db.execute(select(User).where(User.email == normalized_email))
    existing = result.scalar_one_or_none()
    if existing is not None:
        return

    admin = User(
        name=settings.ADMIN_NAME.strip() or "Match Referee",
        email=normalized_email,
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        role="admin",
    )
    db.add(admin)
    try:
        await db.commit()
        logger.info("Seeded admin account: %s", normalized_email)
    except IntegrityError:
        await db.rollback()
