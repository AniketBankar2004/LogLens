
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from db import get_db
from dependencies.auth import get_current_user
from dependencies.api_key import get_current_project
from models import Log, Project, User
from schemas.logs import LogResponse,LogIngestRequest


router = APIRouter(
    prefix="/api/projects/{project_id}/logs",
    tags=["Logs"]
)


# Verify that the project belongs to the authenticated user.
def verify_project_access(
    project_id: int,
    current_user: User,
    db: Session
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return project

@router.post("", status_code=202)
def ingest_log(
    log_data: LogIngestRequest,
    db: Session = Depends(get_db),
    project: Project = Depends(get_current_project)
):

    new_log = Log(
        project_id=project.id,
        ts=log_data.ts,
        service=log_data.service,
        level=log_data.level,
        message=log_data.message,
        stack_trace=log_data.stack_trace,
        attributes=log_data.attributes,
        fingerprint=log_data.fingerprint
    )

    try:
        db.add(new_log)
        db.commit()
        db.refresh(new_log)

        return {
            "message": "Log ingested successfully",
            "log_id": new_log.id,
            "received_at": new_log.received_at
        }

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to ingest log"
        )

# 1. Get logs with pagination and filters
@router.get("/", response_model=list[LogResponse])
def get_logs(
    project_id: int,
    service: str | None = None,
    level: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, current_user, db)

    query = db.query(Log).filter(
        Log.project_id == project_id
    )

    if service:
        query = query.filter(Log.service == service)

    if level:
        query = query.filter(Log.level == level.upper())

    if start_time:
        query = query.filter(Log.ts >= start_time)

    if end_time:
        query = query.filter(Log.ts <= end_time)

    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=400,
            detail="start_time must be before end_time"
        )

    return (
        query
        .order_by(Log.ts.desc(), Log.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


# 2. Search logs by message text
@router.get("/search", response_model=list[LogResponse])
def search_logs(
    project_id: int,
    q: str = Query(min_length=1, max_length=500),
    service: str | None = None,
    level: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, current_user, db)

    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=400,
            detail="start_time must be before end_time"
        )

    query = db.query(Log).filter(
        Log.project_id == project_id,
        Log.message.ilike(f"%{q}%")
    )

    if service:
        query = query.filter(Log.service == service)

    if level:
        query = query.filter(Log.level == level.upper())

    if start_time:
        query = query.filter(Log.ts >= start_time)

    if end_time:
        query = query.filter(Log.ts <= end_time)

    return (
        query
        .order_by(Log.ts.desc(), Log.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


# 3. List distinct services that have sent logs
@router.get("/services")
def get_log_services(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, current_user, db)

    services = (
        db.query(Log.service)
        .filter(Log.project_id == project_id)
        .distinct()
        .order_by(Log.service)
        .all()
    )

    return {
        "services": [service[0] for service in services]
    }


# 4. List distinct log levels present in the project
@router.get("/levels")
def get_log_levels(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, current_user, db)

    levels = (
        db.query(Log.level)
        .filter(Log.project_id == project_id)
        .distinct()
        .order_by(Log.level)
        .all()
    )

    return {
        "levels": [level[0] for level in levels]
    }


# 5. Get log statistics
@router.get("/stats")
def get_log_stats(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, current_user, db)

    total_logs = (
        db.query(func.count(Log.id))
        .filter(Log.project_id == project_id)
        .scalar()
    )

    level_rows = (
        db.query(Log.level, func.count(Log.id))
        .filter(Log.project_id == project_id)
        .group_by(Log.level)
        .all()
    )

    service_rows = (
        db.query(Log.service, func.count(Log.id))
        .filter(Log.project_id == project_id)
        .group_by(Log.service)
        .all()
    )

    return {
        "project_id": project_id,
        "total_logs": total_logs,
        "by_level": {
            level: count for level, count in level_rows
        },
        "by_service": {
            service: count for service, count in service_rows
        }
    }


# 6. Get one specific log
@router.get("/{log_id}", response_model=LogResponse)
def get_log(
    project_id: int,
    log_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, current_user, db)

    log = db.query(Log).filter(
        Log.id == log_id,
        Log.project_id == project_id
    ).first()

    if not log:
        raise HTTPException(
            status_code=404,
            detail="Log not found"
        )

    return log

