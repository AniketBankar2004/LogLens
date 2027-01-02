from fastapi import Depends, HTTPException, Header, status
from sqlalchemy.orm import Session

from db import get_db
from models import Project
from utils.security import hash_api_key  # Use your actual import path

def get_current_project(
    api_key: str = Header(..., alias="X-API-Key"),
    db: Session = Depends(get_db)
):
    # Hash the incoming API key
    api_key_hash = hash_api_key(api_key)

    # Find the project associated with this API key
    project = db.query(Project).filter(
        Project.api_key_hash == api_key_hash
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid project API key"
        )

    return project