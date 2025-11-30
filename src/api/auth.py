"""Authentication routes (fake auth for demo)."""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import uuid

from ..db import create_user, get_user_by_email, get_user_by_id

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    token: str
    user_id: str
    email: str


class UserResponse(BaseModel):
    user_id: str
    email: str


# Simple in-memory token store (fake auth)
_tokens: dict[str, str] = {}  # token -> user_id


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Get current user ID from token. Returns None if not authenticated."""
    if not credentials:
        return None

    token = credentials.credentials
    user_id = _tokens.get(token)

    if not user_id:
        return None

    return user_id


def require_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Require authenticated user. Raises 401 if not authenticated."""
    user_id = get_current_user(credentials)
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user_id


@router.post("/register", response_model=AuthResponse)
async def register(request: RegisterRequest):
    """Register a new user."""
    # Check if user exists
    existing = get_user_by_email(request.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create user
    user = create_user(request.email, request.password)

    # Generate token
    token = str(uuid.uuid4())
    _tokens[token] = user.id

    return AuthResponse(
        token=token,
        user_id=user.id,
        email=user.email,
    )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """Login and get a token."""
    user = get_user_by_email(request.email)

    if not user or user.password_hash != request.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Generate token
    token = str(uuid.uuid4())
    _tokens[token] = user.id

    return AuthResponse(
        token=token,
        user_id=user.id,
        email=user.email,
    )


@router.get("/me", response_model=UserResponse)
async def get_me(user_id: str = Depends(require_user)):
    """Get current user info."""
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return UserResponse(
        user_id=user.id,
        email=user.email,
    )


@router.post("/logout")
async def logout(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Logout and invalidate token."""
    if credentials:
        token = credentials.credentials
        _tokens.pop(token, None)

    return {"message": "Logged out"}
