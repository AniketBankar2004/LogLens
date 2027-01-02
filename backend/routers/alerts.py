
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from db import get_db
from dependencies.auth import get_current_user
from models import AlertRule, AlertHistory, Project, User
from schemas.alerts import (
    AlertCreate,
    AlertUpdate,
    AlertResponse,
    AlertToggle,
    AlertHistoryResponse,
)

router = APIRouter(
    tags=["Alerts"]
)


# Verify that the project belongs to the logged-in user
def verify_project_access(
    project_id: int,
    db: Session,
    user_id: int
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == user_id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return project


# Verify that an alert belongs to a project owned by the user
def get_user_alert(
    alert_id: int,
    db: Session,
    user_id: int
):
    alert = (
        db.query(AlertRule)
        .join(Project, AlertRule.project_id == Project.id)
        .filter(
            AlertRule.id == alert_id,
            Project.user_id == user_id
        )
        .first()
    )

    if not alert:
        raise HTTPException(
            status_code=404,
            detail="Alert not found"
        )

    return alert


# 1. Create an alert rule
@router.post(
    "/api/projects/{project_id}/alerts",
    response_model=AlertResponse,
    status_code=201
)
def create_alert(
    project_id: int,
    alert_data: AlertCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, db, current_user.id)

    if not any([
        alert_data.service,
        alert_data.level,
        alert_data.pattern
    ]):
        raise HTTPException(
            status_code=400,
            detail="At least one alert condition (service, level, or pattern) is required"
        )

    new_alert = AlertRule(
        project_id=project_id,
        **alert_data.model_dump()
    )

    try:
        db.add(new_alert)
        db.commit()
        db.refresh(new_alert)
        return new_alert

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to create alert"
        )


# 2. List alert rules for a project
@router.get(
    "/api/projects/{project_id}/alerts",
    response_model=list[AlertResponse]
)
def get_project_alerts(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, db, current_user.id)

    return db.query(AlertRule).filter(
        AlertRule.project_id == project_id
    ).order_by(AlertRule.created_at.desc()).all()


# 3. Get one alert
@router.get(
    "/api/alerts/{alert_id}",
    response_model=AlertResponse
)
def get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_user_alert(alert_id, db, current_user.id)


# 4. Update an alert
@router.put(
    "/api/alerts/{alert_id}",
    response_model=AlertResponse
)
def update_alert(
    alert_id: int,
    alert_data: AlertUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = get_user_alert(alert_id, db, current_user.id)

    updates = alert_data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    for field, value in updates.items():
        setattr(alert, field, value)

    if not any([
        alert.service,
        alert.level,
        alert.pattern
    ]):
        raise HTTPException(
            status_code=400,
            detail="At least one alert condition (service, level, or pattern) is required"
        )

    try:
        db.commit()
        db.refresh(alert)
        return alert

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update alert"
        )


# 5. Delete an alert
@router.delete(
    "/api/alerts/{alert_id}",
    status_code=204
)
def delete_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = get_user_alert(alert_id, db, current_user.id)

    try:
        db.delete(alert)
        db.commit()
        return None

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete alert"
        )


# 6. Enable or disable an alert
@router.patch(
    "/api/alerts/{alert_id}/toggle",
    response_model=AlertResponse
)
def toggle_alert(
    alert_id: int,
    toggle_data: AlertToggle,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = get_user_alert(alert_id, db, current_user.id)

    alert.is_active = toggle_data.is_active

    try:
        db.commit()
        db.refresh(alert)
        return alert

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to toggle alert"
        )


# 7. Get alert history for a project
@router.get(
    "/api/projects/{project_id}/alerts/history",
    response_model=list[AlertHistoryResponse]
)
def get_alert_history(
    project_id: int,
    alert_rule_id: int | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(project_id, db, current_user.id)

    query = db.query(AlertHistory).filter(
        AlertHistory.project_id == project_id
    )

    if alert_rule_id is not None:
        query = query.filter(
            AlertHistory.alert_rule_id == alert_rule_id
        )

    return (
        query
        .order_by(AlertHistory.triggered_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
