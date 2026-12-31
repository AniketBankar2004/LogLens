import secrets
import hashlib

import os
import hashlib
import secrets

from datetime import datetime, timedelta, timezone

import jwt

from dotenv import load_dotenv

load_dotenv()

from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)


# Password hashing configuration
password_hasher = PasswordHasher()


# -----------------------------
# PASSWORD SECURITY
# -----------------------------

def hash_password(password: str) -> str:
    """
    Hash a password using Argon2id.
    """

    return password_hasher.hash(password)


def verify_password(
    password: str,
    hashed_password: str
) -> bool:
    """
    Verify a password against its stored hash.
    """

    try:
        return password_hasher.verify(
            hashed_password,
            password
        )

    except (
        VerifyMismatchError,
        VerificationError,
        InvalidHashError
    ):
        return False


# -----------------------------
# JWT ACCESS TOKEN
# -----------------------------

def create_access_token(user_id: int) -> str:

    secret_key = os.environ["JWT_SECRET_KEY"]

    expires_in = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    )

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=expires_in),
    }

    token = jwt.encode(
        payload,
        secret_key,
        algorithm="HS256"
    )

    return token


# -----------------------------
# REFRESH TOKEN
# -----------------------------

def generate_refresh_token() -> str:
    """
    Generate a cryptographically secure random token.
    """

    return secrets.token_urlsafe(64)


def hash_refresh_token(token: str) -> str:
    """
    Hash refresh token before storing it in DB.
    """

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()



def generate_api_key():

    random_key = secrets.token_urlsafe(32)

    return f"ll_live_{random_key}"


def hash_api_key(api_key: str):

    return hashlib.sha256(
        api_key.encode("utf-8")
    ).hexdigest()