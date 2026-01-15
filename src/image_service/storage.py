from typing import cast

from redis import Redis as SyncRedis
from redis.asyncio import Redis as AsyncRedis

from .config import settings
from .models import JobState


async def set_job_state(redis: AsyncRedis, job_id: str, state: JobState) -> None:
    """Store job state in Redis with TTL."""
    await redis.setex(
        f"job:{job_id}",
        settings.job_ttl_seconds,
        state.model_dump_json(),
    )


async def get_job_state(redis: AsyncRedis, job_id: str) -> JobState | None:
    """Retrieve job state from Redis."""
    data = await redis.get(f"job:{job_id}")
    if not data:
        return None
    return JobState.model_validate_json(data)


def set_job_state_sync(redis: SyncRedis, job_id: str, state: JobState) -> None:
    """Store job state in Redis with TTL (synchronous version for workers)."""
    redis.setex(
        f"job:{job_id}",
        settings.job_ttl_seconds,
        state.model_dump_json(),
    )


def get_job_state_sync(redis: SyncRedis, job_id: str) -> JobState | None:
    """Retrieve job state from Redis (synchronous version for workers)."""
    data = cast(bytes | None, redis.get(f"job:{job_id}"))
    if not data:
        return None
    return JobState.model_validate_json(data)
