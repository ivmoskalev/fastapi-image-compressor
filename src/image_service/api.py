import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, cast

import aiofiles
from confluent_kafka import Producer
from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from redis.asyncio import Redis

from .config import settings
from .models import JobMessage, JobState
from .storage import get_job_state, set_job_state

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/gif"}


def get_redis() -> Redis:
    return cast(Redis, Redis.from_url(settings.redis_url))


def get_producer() -> Producer:
    return Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    data_dir = Path(settings.data_dir)
    (data_dir / "original").mkdir(parents=True, exist_ok=True)
    (data_dir / "processed").mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(lifespan=lifespan)


def validate_file(file: UploadFile) -> str:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=422, detail="Unsupported content type")

    if not file.filename:
        raise HTTPException(status_code=422, detail="Filename required")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=422, detail="Unsupported file extension")

    return ext


@app.post("/images/process", status_code=202)
async def upload_image(
    file: UploadFile,
    redis: Annotated[Redis, Depends(get_redis)],
    producer: Annotated[Producer, Depends(get_producer)],
) -> dict[str, str]:
    ext = validate_file(file)

    job_id = str(uuid.uuid4())
    input_path = Path(settings.data_dir) / "original" / f"{job_id}{ext}"
    output_dir = str(Path(settings.data_dir) / "processed")

    async with aiofiles.open(input_path, "wb") as f:
        content = await file.read()
        if len(content) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File too large")
        await f.write(content)

    now = time.time()
    await set_job_state(
        redis,
        job_id,
        JobState(status="queued", created_at=now, updated_at=now),
    )

    message = JobMessage(
        job_id=job_id,
        input_path=str(input_path),
        output_dir=output_dir,
        jpeg_quality=settings.jpeg_quality,
    )

    producer.produce(
        settings.kafka_topic,
        key=job_id.encode(),
        value=message.model_dump_json().encode(),
    )
    producer.flush()

    return {"job_id": job_id}


@app.get("/jobs/{job_id}")
async def get_job_status(job_id: str, redis: Annotated[Redis, Depends(get_redis)]) -> JobState:
    state = await get_job_state(redis, job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Job not found")
    return state


@app.get("/jobs/{job_id}/result")
async def get_job_result(job_id: str, redis: Annotated[Redis, Depends(get_redis)]) -> FileResponse:
    state = await get_job_state(redis, job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Job not found")
    if state.status == "failed":
        raise HTTPException(status_code=500, detail=state.error or "Processing failed")
    if state.status != "done":
        raise HTTPException(status_code=425, detail="Job not ready")
    if not state.output_path:
        raise HTTPException(status_code=500, detail="Output path missing")

    media_type = "image/gif" if state.output_format == "gif" else "image/jpeg"
    return FileResponse(state.output_path, media_type=media_type)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz(redis: Annotated[Redis, Depends(get_redis)]) -> dict[str, str]:
    try:
        await redis.ping()  # type: ignore[misc]
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Redis unavailable: {e}") from e
    return {"status": "ready"}
