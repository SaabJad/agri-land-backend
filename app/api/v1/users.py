from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
import httpx

from app.core.database import get_db
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.services.cache_service import invalidate_farm_context_cache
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
    
    # Re-query to load relationship and avoid MissingGreenlet
    result = await db.execute(
        select(User).options(selectinload(User.farms)).where(User.id == new_user.id)
    )
    new_user = result.scalar_one()
    await invalidate_farm_context_cache(user_id=new_user.id)
    
    return new_user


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
    
    return user


class GoogleAuthRequest(BaseModel):
    token: str

@router.post("/auth/google", response_model=UserResponse)
async def google_auth(
    body: GoogleAuthRequest,
    db: AsyncSession = Depends(get_db)
):
    """Sign in or register with a Google ID token from the frontend."""
    # Verify the access token by calling Google's userinfo endpoint
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {body.token}"}
        )

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid Google token")

    info = resp.json()
    email = info.get("email")
    full_name = info.get("name", "")

    if not email:
        raise HTTPException(status_code=400, detail="Google token missing email")

    # Find existing user or create one
    result = await db.execute(
        select(User).options(selectinload(User.farms)).where(User.email == email)
    )
    user = result.scalar_one_or_none()

    is_new = user is None

    if is_new:
        user = User(
            email=email,
            full_name=full_name,
            hashed_password="",   # will be set after the password step
            is_active=True,
            accessibility_settings={},
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    # Reload farms for existing users (new users have none yet)
    if not is_new:
        farms_result = await db.execute(
            select(User).options(selectinload(User.farms)).where(User.id == user.id)
        )
        user = farms_result.scalar_one()

    user_data = {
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
        # These two flags drive the frontend routing regardless of is_new:
        # needs_password → show the "set a password" step
        # has_farms      → skip the onboarding wizard (go straight to dashboard)
        "needs_password": user.hashed_password == "",
        "has_farms": len(user.farms) > 0,
    }
    return user_data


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
