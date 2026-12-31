
import os
from datetime import datetime, timedelta, timezone
from dependencies.csrf import verify_csrf_origin
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status
)
from utils.rate_limiter import limiter
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from db import get_db
from models import User, RefreshToken
from schemas.auth import (
    UserRegister,
    UserLogin,
    RegisterResponse,
    UserResponse,
    TokenResponse
)
from utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token
)
from dependencies.auth import get_current_user


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)




@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):

    # Normalize email
    email = user_data.email.strip().lower()

    # Check if user already exists
    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )

    # Hash password
    hashed_password = hash_password(user_data.password)

    # Create new user
    new_user = User(
        name=user_data.name.strip(),
        email=email,
        password_hash=hashed_password
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )

    return RegisterResponse(
        message="User registered successfully",
        user=UserResponse.model_validate(new_user)
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK
)
@limiter.limit("5/minute")
def login_user(
    request: Request,
    user_data: UserLogin,
    response: Response,
    db: Session = Depends(get_db)
):

    # Normalize email
    email = user_data.email.strip().lower()

    # Find user
    user = db.query(User).filter(
        User.email == email
    ).first()

    # Verify credentials
    if not user or not verify_password(
        user_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    # Generate access token
    access_token = create_access_token(user.id)

    # Generate refresh token
    refresh_token = generate_refresh_token()

    # Hash refresh token before database storage
    refresh_token_hash = hash_refresh_token(refresh_token)

    # Calculate refresh token expiry
    refresh_days = int(
        os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
    )

    expires_at = datetime.now(timezone.utc) + timedelta(
        days=refresh_days
    )

    # Create refresh token database record
    new_refresh_token = RefreshToken(
        user_id=user.id,
        token_hash=refresh_token_hash,
        expires_at=expires_at
    )

    try:
        db.add(new_refresh_token)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )

    # Configure refresh token cookie
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
        max_age=refresh_days * 24 * 60 * 60,
        path="/api/auth"
    )

    # Return access token
    expires_in = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    ) * 60

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in
    )
    

@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK
)
def refresh_access_token(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _: None = Depends(verify_csrf_origin)
):

    # Get refresh token from HTTP-only cookie
    refresh_token = request.cookies.get("refresh_token")

    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing"
        )

    # Hash incoming token
    token_hash = hash_refresh_token(refresh_token)

    # Find corresponding database record
    stored_token = (
    db.query(RefreshToken)
    .filter(RefreshToken.token_hash == token_hash)
    .with_for_update()
    .first()
)

    if not stored_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

        # Check revocation
    if stored_token.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked"
        )

    # Check expiry
    stored_expiry = stored_token.expires_at

    # SQLite may return naive datetimes even when timezone=True.
    # Our application stores these timestamps in UTC.
    if stored_expiry.tzinfo is None:
        stored_expiry = stored_expiry.replace(tzinfo=timezone.utc)
    else:
        stored_expiry = stored_expiry.astimezone(timezone.utc)

    if stored_expiry <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired"
        )
    
    # Generate replacement refresh token
    new_refresh_token = generate_refresh_token()

    new_token_hash = hash_refresh_token(
        new_refresh_token
    )

    refresh_days = int(
        os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
    )

    expires_at = datetime.now(timezone.utc) + timedelta(
        days=refresh_days
    )

    try:
        # Revoke old token
        stored_token.revoked_at = datetime.now(timezone.utc)

        # Store replacement token
        replacement = RefreshToken(
            user_id=stored_token.user_id,
            token_hash=new_token_hash,
            expires_at=expires_at
        )

        db.add(replacement)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh failed"
        )

    # Set replacement refresh cookie
    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
        max_age=refresh_days * 24 * 60 * 60,
        path="/api/auth"
    )

    # Generate new access token
    access_token = create_access_token(
        stored_token.user_id
    )

    expires_in = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    ) * 60

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in
    )


@router.get(
    "/me",
    response_model=UserResponse
)
def get_me(
    current_user: User = Depends(get_current_user)
):

    return current_user
    
@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _: None = Depends(verify_csrf_origin)
):
    raw_token = request.cookies.get("refresh_token")

    if raw_token:
        token_hash = hash_refresh_token(raw_token)

        stored_token = (
            db.query(RefreshToken)
            .filter(RefreshToken.token_hash == token_hash)
            .first()
        )

        if stored_token and stored_token.revoked_at is None:
            stored_token.revoked_at = datetime.now(timezone.utc)
            db.commit()

    response.delete_cookie(
        key="refresh_token",
        path="/api/auth",
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="lax"
    )

    return {"message": "Logged out successfully"}