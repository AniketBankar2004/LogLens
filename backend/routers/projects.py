from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import Project
from schemas.project import ProjectCreate, ProjectResponse
from utils.security import generate_api_key, hash_api_key

router = APIRouter(
    prefix="/api/projects",
    tags=["Projects"]
)


@router.post("/", response_model=ProjectResponse, status_code=201)
def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db)
):

    # Generate API key
    api_key = generate_api_key()

    # Hash API key before storing
    api_key_hash = hash_api_key(api_key)

    # Create project
    new_project = Project(
        name=project_data.name,
        api_key_hash=api_key_hash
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