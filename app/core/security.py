"""
Security utilities for password hashing and JWT token management.

Team Note: This module handles:
- Password hashing with bcrypt (direct, no passlib wrapper)
- JWT token creation and verification
- User authentication helpers

NOTE: We call bcrypt directly instead of via passlib because passlib 1.7.4
is unmaintained and broken with bcrypt >= 4.0. The bcrypt library is already
installed and works perfectly on its own.
"""
from datetime import datetime, timedelta
from typing import Optional
import bcrypt
from jose import JWTError, jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    """
    Hash a plain password using bcrypt.

    Args:
        password: Plain text password

    Returns:
        str: Hashed password (bcrypt hash string)
    """
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain password against a bcrypt hashed password.

    Args:
        plain_password: Plain text password from user
        hashed_password: Stored hashed password

    Returns:
        bool: True if password matches
    """
    plain_bytes  = plain_password.encode("utf-8")
    hashed_bytes = hashed_password.encode("utf-8")
    return bcrypt.checkpw(plain_bytes, hashed_bytes)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token.
    
    Args:
        data: Payload to encode (e.g., {"sub": user_email})
        expires_delta: Token expiration time (defaults to 30 minutes)
        
    Returns:
        str: Encoded JWT token
        
    Example:
        token = create_access_token({"sub": "farmer@example.com"})
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    """
    Decode and verify a JWT access token.
    
    Args:
        token: JWT token string
        
    Returns:
        Optional[dict]: Decoded payload if valid, None otherwise
        
    Example:
        payload = decode_access_token(token)
        if payload:
            user_email = payload.get("sub")
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None
