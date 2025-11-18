from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

JobStatus = Literal["pending", "running", "completed", "failed"]


class MediaJobCreate(BaseModel):
    input_params: dict[str, Any] = Field(..., description="Parameters for the media job")
    provider_reference: str | None = Field(
        default=None,
        description="Optional provider reference/id associated with the job",
    )


class MediaJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    status: JobStatus
    input_params: dict[str, Any]
    result: dict[str, Any] | None = None
    error_message: str | None = None
    provider_reference: str | None = None


class MediaJobWebhookUpdate(BaseModel):
    job_id: int
    status: Literal["completed", "failed"]
    result: dict[str, Any] | None = None
    error_message: str | None = None
    provider_reference: str | None = None

