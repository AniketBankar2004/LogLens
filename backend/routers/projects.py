from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from models import Project, User, Log
from schemas.usage import ProjectUsageResponse
from dependencies.auth import get_current_user
from db import get_db
from models import Project,User
from schemas.project import ProjectCreate, ProjectResponse,ProjectListResponse,ProjectUpdate
from utils.security import generate_api_key, hash_api_key

router = APIRouter(
    prefix="/api/projects",
    tags=["Projects"]
)

@router.get("/",response_model=list[ProjectListResponse],status_code=200)

def get_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    projects = db.query(Project).filter(
    Project.user_id == current_user.id
    ).all()

    return projects

@router.get("/{project_id}", response_model=ProjectListResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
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

@router.post("/{project_id}/regenerate-key")
def regenerate_api_key(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Find project belonging to logged-in user
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    try:
        # Generate new API key
        new_api_key = generate_api_key()

        # Hash new API key
        new_api_key_hash = hash_api_key(new_api_key)

        # Replace old API key hash
        project.api_key_hash = new_api_key_hash

        db.commit()
        db.refresh(project)

        return {
            "message": "API key regenerated successfully",
            "project_id": project.id,
            "api_key": new_api_key
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to regenerate API key"
        )

@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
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

    try:
        db.delete(project)
        db.commit()

        return None

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete project"
        )

@router.put("/{project_id}", response_model=ProjectListResponse)
def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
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

    project.name = project_data.name

    try:
        db.commit()
        db.refresh(project)

        return project

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update project"
        )



@router.post("/", response_model=ProjectResponse, status_code=201)
def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Generate API key
    api_key = generate_api_key()

    # Hash API key before storing
    api_key_hash = hash_api_key(api_key)

    # Associate project with logged-in user
    new_project = Project(
        name=project_data.name,
        api_key_hash=api_key_hash,
        user_id=current_user.id
    )

    try:
        db.add(new_project)
        db.commit()
        db.refresh(new_project)

        return ProjectResponse(
            id=new_project.id,
            name=new_project.name,
            api_key=api_key,
            created_at=new_project.created_at
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to create project"
        )

@router.get(
    "/{project_id}/usage",
    response_model=ProjectUsageResponse
)
def get_project_usage(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify project ownership
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    # Total logs and first/latest received timestamps
    total_logs, first_log_at, last_log_at = db.query(
        func.count(Log.id),
        func.min(Log.received_at),
        func.max(Log.received_at)
    ).filter(
        Log.project_id == project_id
    ).one()

    # Count logs by severity
    level_results = db.query(
        Log.level,
        func.count(Log.id)
    ).filter(
        Log.project_id == project_id
    ).group_by(
        Log.level
    ).all()

    logs_by_level = {
        level: count
        for level, count in level_results
    }

    # Count logs by service
    service_results = db.query(
        Log.service,
        func.count(Log.id)
    ).filter(
        Log.project_id == project_id
    ).group_by(
        Log.service
    ).all()

    logs_by_service = {
        service: count
        for service, count in service_results
    }

    return ProjectUsageResponse(
        project_id=project_id,
        total_logs=total_logs,
        logs_by_level=logs_by_level,
        logs_by_service=logs_by_service,
        first_log_at=first_log_at,
        last_log_at=last_log_at
    )
