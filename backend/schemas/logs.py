
from datetime import datetime
from pydantic import BaseModel, ConfigDict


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

