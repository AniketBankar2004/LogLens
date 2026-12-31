
import os

from fastapi import HTTPException, Request, status


def verify_csrf_origin(request: Request):
    allowed_origins = {
        origin.strip()
        for origin in os.getenv(
            "FRONTEND_ORIGINS",
            "http://localhost:5173"
        ).split(",")
        if origin.strip()
    }

    origin = request.headers.get("origin")

    if not origin or origin not in allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid request origin"
        )
