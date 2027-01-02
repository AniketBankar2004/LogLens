
import os
from contextlib import asynccontextmanager
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from utils.rate_limiter import limiter
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from routers.logs import router as logs_router
from routers.projects import router as project_router
from routers.ingest import router as ingest_router
from routers.auth import router as auth_router
from db import Base, engine, get_db
import models
from routers.alerts import router as alert_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)
app.include_router(alert_router)

# Frontend origins allowed to communicate with this backend
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)

app.include_router(auth_router)
app.include_router(project_router)
app.include_router(logs_router)
app.include_router(ingest_router)

# Basic API health check (does not depend on database)
@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "LogLens API"
    }


# Database health check
@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "database": "connected"
        }
    except Exception:
        return {
            "status": "error",
            "database": "unavailable"
        }

@app.get("/health/worker")
def worker_health():
    return {
        "status": "not_configured",
        "worker": "not_implemented",
        "message": "Background worker has not been implemented yet"
    }