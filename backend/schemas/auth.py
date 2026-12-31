
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# -------------------------
# REGISTRATION
# -------------------------

class UserRegister(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )


# -------------------------
# LOGIN
# -------------------------

class UserLogin(BaseModel):

    email: EmailStr

    password: str = Field(
        min_length=1,
        max_length=128
    )


# -------------------------
# USER RESPONSE
# -------------------------

class UserResponse(BaseModel):

    id: int
    name: str
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# TOKEN RESPONSE
# -------------------------

class TokenResponse(BaseModel):

    access_token: str
    token_type: str = "bearer"
    expires_in: int


# -------------------------
# REGISTRATION RESPONSE
# -------------------------

class RegisterResponse(BaseModel):

    message: str
    user: UserResponse
