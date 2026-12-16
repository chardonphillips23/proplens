from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.security import create_access_token, hash_password, login_limiter, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    """The caller's IP, used to key the login rate limiter.

    Behind CloudFront and the load balancer, request.client is the load balancer. CloudFront sets
    CloudFront-Viewer-Address ("ip:port") itself, so clients can't forge it, and the load balancer only
    accepts requests that came through CloudFront. Trust it only when CLIENT_IP_HEADER names it.
    """
    header = get_settings().client_ip_header
    if header:
        value = request.headers.get(header)
        if value:
            return value.rsplit(":", 1)[0] if ":" in value else value
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create an account and return a token, so the user is signed in straight away."""
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from None
    token, expires_in = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    if not login_limiter.allow(_client_ip(request)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many sign-in attempts. Try again in a minute.")

    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    # Same message whether the email or the password is wrong, so the response
    # doesn't reveal which emails have accounts.
    if not verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")
    token, expires_in = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post("/demo", response_model=TokenResponse)
def demo_login(request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    """Sign in as the shared demo account without a password.

    Lets a recruiter try saved searches in one click, without the demo
    password ever being shipped in the website's code. Disabled unless
    DEMO_LOGIN_ENABLED=true, and shares the login rate limit.
    """
    settings = get_settings()
    if not settings.demo_login_enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demo sign-in is not enabled.")
    if not login_limiter.allow(f"demo:{_client_ip(request)}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many sign-in attempts. Try again in a minute.")
    user = db.scalar(select(User).where(User.email == settings.demo_email.lower()))
    if user is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The demo account hasn't been created yet.")
    token, expires_in = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
