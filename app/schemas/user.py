from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Dict, List
from datetime import datetime
from app.schemas.farm import FarmSummary


# User Schemas 

class UserBase(BaseModel):
    """Base user schema with common fields"""
    email: EmailStr
    full_name: Optional[str] = None
    phone_number: Optional[str] = None


class UserCreate(UserBase):
    """Schema for creating a new user"""
    password: str = Field(..., min_length=8, description="Password (min 8 characters)")
    accessibility_settings: Optional[Dict] = Field(default_factory=dict)


class UserUpdate(BaseModel):
    """Schema for updating user profile"""
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    accessibility_settings: Optional[Dict] = None
    password: Optional[str] = Field(None, min_length=8)


class UserResponse(UserBase):
    """Schema for user responses (excludes password)"""
    id: int
    is_active: bool
    is_superuser: bool
    accessibility_settings: Dict
    created_at: datetime
    farms: List[FarmSummary] = []
    is_new: Optional[bool] = None                  # set by /auth/google
    needs_password: Optional[bool] = None          # set by /auth/google — hashed_password is empty
    has_farms: Optional[bool] = None               # set by /auth/google — user already has farms
    requires_verification: Optional[bool] = None   # set on signup — email OTP not yet confirmed
    otp_debug: Optional[str] = None               # returned when email sending fails (dev fallback)

    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    """Schema for user login"""
    email: EmailStr
    password: str


class Token(BaseModel):
    """Schema for JWT token response"""
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Schema for decoded token data"""
    email: Optional[str] = None
