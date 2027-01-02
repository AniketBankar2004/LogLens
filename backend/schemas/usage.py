from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ProjectUsageResponse(BaseModel):
    project_id: int
    total_logs: int
    logs_by_level: dict[str, int]
    logs_by_service: dict[str, int]
    first_log_at: datetime | None
    last_log_at: datetime | None