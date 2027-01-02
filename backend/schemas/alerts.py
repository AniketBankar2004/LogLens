from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AlertCreate(BaseModel):
    service: str | None = Field(default=None, max_length=100)
    level: str | None = Field(default=None, max_length=10)
    pattern: str | None = None
    threshold: int = Field(default=1, ge=1)
    window_minutes: int = Field(default=5, ge=1)
    cooldown_minutes: int = Field(default=15, ge=0)


class AlertUpdate(BaseModel):
    service: str | None = Field(default=None, max_length=100)
    level: str | None = Field(default=None, max_length=10)
    pattern: str | None = None
    threshold: int | None = Field(default=None, ge=1)
    window_minutes: int | None = Field(default=None, ge=1)
    cooldown_minutes: int | None = Field(default=None, ge=0)


class AlertResponse(BaseModel):
    id: int
    project_id: int
    service: str | None
    level: str | None
    pattern: str | None
    threshold: int
    window_minutes: int
    cooldown_minutes: int
    last_fired_at: datetime | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AlertToggle(BaseModel):
    is_active: bool


class AlertHistoryResponse(BaseModel):
    id: int
    project_id: int
    alert_rule_id: int | None
    triggered_at: datetime
    matched_count: int
    message: str

    model_config = ConfigDict(from_attributes=True)