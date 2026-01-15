from typing import Literal

from pydantic import BaseModel


class JobMessage(BaseModel):
    job_id: str
    input_path: str
    output_dir: str
    jpeg_quality: int


class JobState(BaseModel):
    status: Literal["queued", "processing", "done", "failed"]
    output_path: str | None = None
    output_format: Literal["jpeg", "gif"] | None = None
    error: str | None = None
    created_at: float
    updated_at: float
