
import pytest
import os
from datetime import datetime, timedelta, timezone

import jwt

from models import RefreshToken
from utils.security import hash_refresh_token


def register_user(client, email="tester@example.com"):
    return client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": email,
            "password": "TestPassword123"
        }
    )


def login_user(client, email="tester@example.com"):
    return client.post(
        "/api/auth/login",
        json={
            "email": email,
            "password": "TestPassword123"
        }
    )


def test_register_success(client):
    response = register_user(client)

    assert response.status_code == 201
    data = response.json()

    assert data["message"] == "User registered successfully"
    assert data["user"]["email"] == "tester@example.com"
    assert data["user"]["name"] == "Test User"
    assert "password_hash" not in data["user"]


def test_duplicate_registration(client):
    register_user(client)

    response = register_user(client)

    assert response.status_code == 409
    assert response.json()["detail"] == "Email already registered"


def test_login_success(client):
    register_user(client)

    response = login_user(client)

    assert response.status_code == 200
    data = response.json()

    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 900
    assert "access_token" in data
    assert "refresh_token" in response.cookies


def test_login_wrong_password(client):
    register_user(client)

    response = client.post(
        "/api/auth/login",
        json={
            "email": "tester@example.com",
            "password": "WrongPassword123"
        }
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_unknown_email(client):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "unknown@example.com",
            "password": "TestPassword123"
        }
    )

    assert response.status_code == 401


def test_get_me_success(client):
    register_user(client)
    login_response = login_user(client)

    access_token = login_response.json()["access_token"]

    response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert response.status_code == 200
    assert response.json()["email"] == "tester@example.com"


def test_get_me_without_token(client):
    response = client.get("/api/auth/me")

    assert response.status_code in (401, 403)



def test_refresh_success(client):
    register_user(client)
    login_response = login_user(client)

    old_refresh_token = login_response.cookies.get("refresh_token")

    assert old_refresh_token is not None

    response = client.post("/api/auth/refresh")

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 900

    new_refresh_token = response.cookies.get("refresh_token")

    # Refresh token must be rotated
    assert new_refresh_token is not None
    assert new_refresh_token != old_refresh_token

    # New access token must authenticate successfully
    me_response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": f"Bearer {data['access_token']}"
        }
    )

    assert me_response.status_code == 200
    assert me_response.json()["email"] == "tester@example.com"


def test_refresh_without_cookie(client):
    response = client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["detail"] == "Refresh token missing"


def test_logout_success(client):
    register_user(client)
    login_user(client)

    response = client.post("/api/auth/logout")

    assert response.status_code == 200
    assert response.json()["message"] == "Logged out successfully"


def test_refresh_after_logout(client):
    register_user(client)
    login_user(client)

    logout_response = client.post("/api/auth/logout")

    assert logout_response.status_code == 200

    response = client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["detail"] == "Refresh token missing"



def test_expired_refresh_token(client, db_session):
    register_user(client)
    login_response = login_user(client)

    raw_token = login_response.cookies.get("refresh_token")
    token_hash = hash_refresh_token(raw_token)

    stored_token = (
        db_session.query(RefreshToken)
        .filter(RefreshToken.token_hash == token_hash)
        .first()
    )

    stored_token.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.commit()

    response = client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["detail"] == "Refresh token expired"


def test_revoked_refresh_token(client, db_session):
    register_user(client)
    login_user(client)

    raw_token = client.cookies.get("refresh_token")
    token_hash = hash_refresh_token(raw_token)

    stored_token = (
        db_session.query(RefreshToken)
        .filter(RefreshToken.token_hash == token_hash)
        .first()
    )

    stored_token.revoked_at = datetime.now(timezone.utc)
    db_session.commit()

    response = client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["detail"] == "Refresh token has been revoked"


def test_old_refresh_token_reuse_rejected(client):
    register_user(client)
    login_user(client)

    old_token = client.cookies.get("refresh_token")

    # Rotate the original refresh token
    response = client.post("/api/auth/refresh")
    assert response.status_code == 200

    new_token = client.cookies.get("refresh_token")

    assert new_token is not None
    assert new_token != old_token

    # Attempt to reuse the old token
    client.cookies.set(
        "refresh_token",
        old_token,
        path="/api/auth"
    )

    reuse_response = client.post("/api/auth/refresh")

    assert reuse_response.status_code == 401
    assert reuse_response.json()["detail"] == "Refresh token has been revoked"


def test_invalid_access_token(client):
    response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": "Bearer this-is-not-a-valid-jwt"
        }
    )

    assert response.status_code == 401


def test_expired_access_token(client):
    register_user(client)

    expired_payload = {
        "sub": "1",
        "type": "access",
        "iat": datetime.now(timezone.utc) - timedelta(minutes=30),
        "exp": datetime.now(timezone.utc) - timedelta(minutes=15)
    }

    expired_token = jwt.encode(
        expired_payload,
        os.environ["JWT_SECRET_KEY"],
        algorithm="HS256"
    )

    response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": f"Bearer {expired_token}"
        }
    )

    assert response.status_code == 401

def test_refresh_rejects_untrusted_origin(client):
    response = client.post(
        "/api/auth/refresh",
        headers={
            "Origin": "https://evil.example"
        }
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid request origin"
    
def test_login_rate_limit(client):
    payload = {
        "email": "unknown@example.com",
        "password": "WrongPassword123"
    }

    responses = []

    for _ in range(6):
        response = client.post("/api/auth/login", json=payload)
        responses.append(response.status_code)

    assert responses.count(401) == 5
    assert responses.count(429) == 1        
