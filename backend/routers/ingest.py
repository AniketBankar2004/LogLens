
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from db import get_db
from dependencies.auth import get_current_user
from dependencies.api_key import get_current_project
from models import Log, Project, User
from schemas.logs import LogResponse,LogIngestRequest,LogBatchIngestRequest

router = APIRouter(
    prefix="/api/ingest",
    tags=["Logs"]
)

@router.get("/health", status_code=200)
def health_check():
    return {
        "status": "healthy",
        "message": "LogLens API is running"
    }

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


@router.post("/batch", status_code=202)
def ingest_batch(
    batch_data: LogBatchIngestRequest,
    db: Session = Depends(get_db),
    project: Project = Depends(get_current_project)
):
    try:
        logs_to_insert = []

        for log_data in batch_data.logs:
            new_log = Log(
                project_id=project.id,
                ts=log_data.ts,
                service=log_data.service,
                level=log_data.level,
                message=log_data.message,
                stack_trace=log_data.stack_trace,
                attributes=log_data.attributes,
                fingerprint=None
            )

            logs_to_insert.append(new_log)

        db.add_all(logs_to_insert)
        db.commit()

        return {
            "message": "Batch ingested successfully",
            "total_logs": len(logs_to_insert)
        }

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to ingest batch"
        )