from pydantic import BaseModel, Field
from datetime import datetime


class ProjectCreate(BaseModel):

    name: str = Field(
        min_length=3,
        max_length=100
    )


class ProjectResponse(BaseModel):

    id: int
    name: str
    api_key: str
    created_at: datetime