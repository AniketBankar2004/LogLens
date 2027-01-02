
from datetime import datetime
from pydantic import BaseModel, ConfigDict,Field
from typing import Literal


class LogIngestRequest(BaseModel):
    service: str = Field(min_length=1, max_length=100)

    level: Literal[
        "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
    ]

    message: str = Field(min_length=1)

    ts: datetime

    stack_trace: str | None = None

    attributes: dict = Field(default_factory=dict)

    fingerprint: str | None = Field(
        default=None,
        max_length=16
    )

class LogResponse(BaseModel):
    id: int
    project_id: int
    ts: datetime
    received_at: datetime
    service: str
    level: str
    message: str
    stack_trace: str | None = None
    attributes: dict = {}
    fingerprint: str | None = None

    model_config = ConfigDict(from_attributes=True)

class LogBatchIngestRequest(BaseModel):
    logs: list[LogIngestRequest] = Field(
        min_length=1,
        max_length=500
    )