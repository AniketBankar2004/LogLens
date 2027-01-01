from pydantic import BaseModel, Field,ConfigDict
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


class ProjectUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

class ProjectListResponse(BaseModel):
    id: int
    name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)