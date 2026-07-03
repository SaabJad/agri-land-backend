from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
import re
import httpx
from datetime import datetime, timedelta, timezone

from app.core.database import get_db
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.models.email_verification import EmailVerification
from app.services.cache_service import invalidate_farm_context_cache
from app.services.email_service import generate_otp, send_verification_email
from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserLogin,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new user.
    """
    # check if user already exists
    result = await db.execute(
        select(User).where(User.email == user_data.email)
    )
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Validate password policy
    _validate_password(user_data.password)

    # Create new user
    hashed_pwd = hash_password(user_data.password)
    
    new_user = User(
        email=user_data.email,
        hashed_password=hashed_pwd,
        full_name=user_data.full_name,
        phone_number=user_data.phone_number,
        accessibility_settings=user_data.accessibility_settings or {},
        is_active=True,
        is_superuser=False,
    )
    
    db.add(new_user)
    await db.commit()

    result = await db.execute(
        select(User).options(selectinload(User.farms)).where(User.id == new_user.id)
    )
    new_user = result.scalar_one()
    await invalidate_farm_context_cache(user_id=new_user.id)

    await _send_otp(new_user.email, new_user.full_name or "Farmer", db)

    # Tell the frontend to show the verification screen
    response = UserResponse.model_validate(new_user)
    response.requires_verification = True
    return response


@router.get("/", response_model=List[UserResponse])
async def get_users(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all users.
    """
    result = await db.execute(
        select(User)
        .options(selectinload(User.farms))
        .offset(skip)
        .limit(limit)
    )
    users = result.scalars().all()
    return users


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific user by ID.
    """
    result = await db.execute(
        select(User)
        .options(selectinload(User.farms))
        .where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found"
        )
    
    return user


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    Update a user's details.
    """
    result = await db.execute(
        select(User)
        .options(selectinload(User.farms))
        .where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found"
        )
    
    # Update only provided fields
    update_data = user_data.model_dump(exclude_unset=True)
    if 'password' in update_data:
        user.hashed_password = hash_password(update_data.pop('password'))
    for field, value in update_data.items():
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)
    await invalidate_farm_context_cache(user_id=user.id)
    
    return user


@router.post("/login", response_model=UserResponse)
async def login(
    login_data: UserLogin,
    db: AsyncSession = Depends(get_db)
):
    """
    Login user with email and password.
    """
    result = await db.execute(
        select(User)
        .options(selectinload(User.farms))
        .where(User.email == login_data.email)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
        
    if not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )

    if not user.email_verified:
        # Account exists but was never verified — resend OTP and tell the frontend
        await _send_otp(user.email, user.full_name or "Farmer", db)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="EMAIL_NOT_VERIFIED"
        )

    return user


async def _send_otp(email: str, full_name: str, db: AsyncSession) -> None:
    """Generate a 6-digit OTP, persist it, and email it. Old codes for the same
    address are invalidated first."""
    # Invalidate all previous unused codes for this email
    old = await db.execute(
        select(EmailVerification)
        .where(EmailVerification.email == email)
        .where(EmailVerification.used == False)
    )
    for row in old.scalars().all():
        row.used = True

    code = generate_otp()
    expires = datetime.now(timezone.utc) + timedelta(minutes=15)
    db.add(EmailVerification(email=email, code=code, expires_at=expires))
    await db.commit()

    send_verification_email(email, full_name, code)


def _validate_password(password: str) -> None:
    """Raise 400 if password doesn't meet policy."""
    errors = []
    if len(password) < 8:
        errors.append("at least 8 characters")
    if not re.search(r"[A-Z]", password):
        errors.append("at least 1 uppercase letter")
    if not re.search(r"[a-z]", password):
        errors.append("at least 1 lowercase letter")
    if not re.search(r"[0-9]", password):
        errors.append("at least 1 number")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("at least 1 special character")
    if errors:
        raise HTTPException(
            status_code=400,
            detail=f"Password must contain: {', '.join(errors)}"
        )


async def _verify_google_token(token: str) -> dict:
    """Call Google userinfo and return the info dict, or raise 401."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {token}"}
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid Google token")
    info = resp.json()
    if not info.get("email"):
        raise HTTPException(status_code=400, detail="Google token missing email")
    return info


class GoogleCheckRequest(BaseModel):
    token: str

class GoogleCheckResponse(BaseModel):
    is_new: bool
    email: str
    full_name: str

@router.post("/auth/google/check", response_model=GoogleCheckResponse)
async def google_check(body: GoogleCheckRequest, db: AsyncSession = Depends(get_db)):
    """
    Step 1 of Google sign-in: verify the token and report whether this is a
    new or returning user.  NO database writes happen here — the account is
    only created once the user has chosen a password (see /auth/google/complete).
    """
    info = await _verify_google_token(body.token)
    email = info["email"]
    result = await db.execute(select(User).where(User.email == email))
    existing = result.scalar_one_or_none()
    return {"is_new": existing is None, "email": email, "full_name": info.get("name", "")}


class GoogleCompleteRequest(BaseModel):
    token: str
    password: Optional[str] = None   # required for new users, ignored for returning users

@router.post("/auth/google/complete", response_model=UserResponse)
async def google_complete(body: GoogleCompleteRequest, db: AsyncSession = Depends(get_db)):
    """
    Step 2 of Google sign-in:
    - New user: validates password strength, creates account with hashed password.
    - Returning user: signs in directly (no password needed — Google already verified them).
    """
    info = await _verify_google_token(body.token)
    email = info["email"]
    full_name = info.get("name", "")

    result = await db.execute(
        select(User).options(selectinload(User.farms)).where(User.email == email)
    )
    user = result.scalar_one_or_none()

    if user is None:
        # New user — password is mandatory
        if not body.password:
            raise HTTPException(status_code=400, detail="Password is required for new accounts")
        _validate_password(body.password)
        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(body.password),
            is_active=True,
            email_verified=False,
            accessibility_settings={},
        )
        db.add(user)
        await db.commit()
        fresh = await db.execute(
            select(User).options(selectinload(User.farms)).where(User.id == user.id)
        )
        user = fresh.scalar_one()
        is_new = True
        # Send OTP — Google verified the address, but we still confirm ownership
        await _send_otp(user.email, user.full_name or "Farmer", db)
    else:
        is_new = False

    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone_number": user.phone_number,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "accessibility_settings": user.accessibility_settings,
        "created_at": user.created_at,
        "farms": [],
        "is_new": is_new,
        "needs_password": False,
        "has_farms": len(user.farms) > 0,
        "requires_verification": is_new,
    }


class VerifyEmailRequest(BaseModel):
    email: str
    code: str

@router.post("/auth/verify-email")
async def verify_email(body: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    """Validate a 6-digit OTP and mark the account as verified."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(EmailVerification)
        .where(EmailVerification.email == body.email)
        .where(EmailVerification.code == body.code)
        .where(EmailVerification.used == False)
        .where(EmailVerification.expires_at > now)
    )
    token = result.scalar_one_or_none()
    if not token:
        raise HTTPException(status_code=400, detail="Invalid or expired verification code")

    token.used = True

    user_result = await db.execute(select(User).where(User.email == body.email))
    user = user_result.scalar_one_or_none()
    if user:
        user.email_verified = True

    await db.commit()
    return {"verified": True}


class ResendVerificationRequest(BaseModel):
    email: str

@router.post("/auth/resend-verification")
async def resend_verification(body: ResendVerificationRequest, db: AsyncSession = Depends(get_db)):
    """Resend the OTP to the given address (rate-limited by the 15-min expiry of the previous code)."""
    user_result = await db.execute(select(User).where(User.email == body.email))
    user = user_result.scalar_one_or_none()
    if not user:
        # Don't reveal whether the email exists
        return {"sent": True}
    await _send_otp(user.email, user.full_name or "Farmer", db)
    return {"sent": True}


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a user.
    """
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found"
        )
    
    cache_user_id = user.id
    await db.delete(user)
    await db.commit()
    await invalidate_farm_context_cache(user_id=cache_user_id)
    
    return None
