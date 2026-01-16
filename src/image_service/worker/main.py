import logging
import multiprocessing as mp
import os
import signal
import time
from types import FrameType

from confluent_kafka import OFFSET_END, Consumer, KafkaError, KafkaException, TopicPartition
from redis import Redis

from image_service.config import settings
from image_service.gifsicle import validate_gifsicle
from image_service.image_ops import process_image
from image_service.models import JobMessage, JobState
from image_service.storage import get_job_state_sync, set_job_state_sync

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

shutdown_flag = False


def signal_handler(signum: int, frame: FrameType | None) -> None:
    global shutdown_flag
    logger.info(f"Received signal {signum}, initiating shutdown")
    shutdown_flag = True


def worker_process(worker_id: int, num_workers: int) -> None:
    global shutdown_flag

    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": "image-workers",
            "auto.offset.reset": "latest",
            "enable.auto.commit": False,
        }
    )

    partitions = [
        TopicPartition(settings.kafka_topic, p, OFFSET_END)
        for p in range(settings.kafka_partitions)
        if p % num_workers == worker_id
    ]
    consumer.assign(partitions)

    consumer.poll(timeout=1.0)

    redis_client = Redis.from_url(settings.redis_url)

    partition_nums = [p.partition for p in partitions]
    logger.info(f"Worker {worker_id} started, assigned partitions: {partition_nums}")

    try:
        while not shutdown_flag:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue

            err = msg.error()
            if err is not None:
                if err.code() == KafkaError._PARTITION_EOF:  # type: ignore[attr-defined]
                    continue
                raise KafkaException(err)

            value = msg.value()
            if value is None:
                logger.warning("Received message with no value, skipping")
                consumer.commit(msg)
                continue

            try:
                job = JobMessage.model_validate_json(value)
            except Exception as e:
                logger.error(f"Failed to parse message: {e}")
                consumer.commit(msg)
                continue

            logger.info(f"Worker {worker_id} processing job {job.job_id}")

            current_state = get_job_state_sync(redis_client, job.job_id)
            if not current_state:
                logger.warning(f"Job {job.job_id} not found in Redis, skipping")
                consumer.commit(msg)
                continue

            now = time.time()
            set_job_state_sync(
                redis_client,
                job.job_id,
                JobState(
                    status="processing",
                    created_at=current_state.created_at,
                    updated_at=now,
                ),
            )

            try:
                output_path, output_format = process_image(
                    job.input_path,
                    job.output_dir,
                    job.job_id,
                    jpeg_quality=job.jpeg_quality,
                )

                set_job_state_sync(
                    redis_client,
                    job.job_id,
                    JobState(
                        status="done",
                        output_path=output_path,
                        output_format=output_format,
                        created_at=current_state.created_at,
                        updated_at=time.time(),
                    ),
                )
                logger.info(f"Job {job.job_id} completed: {output_format}")

            except Exception as e:
                logger.error(f"Job {job.job_id} failed: {e}")
                set_job_state_sync(
                    redis_client,
                    job.job_id,
                    JobState(
                        status="failed",
                        error=str(e),
                        created_at=current_state.created_at,
                        updated_at=time.time(),
                    ),
                )

            consumer.commit(msg)

    finally:
        logger.info(f"Worker {worker_id} shutting down")
        consumer.close()
        redis_client.close()


def main() -> None:
    validate_gifsicle()
    mp.set_start_method("spawn")
    num_workers = max(1, (os.cpu_count() or 2) - 1)

    logger.info(f"Starting {num_workers} worker processes")

    processes: list[mp.Process] = []
    for i in range(num_workers):
        p = mp.Process(target=worker_process, args=(i, num_workers))
        p.start()
        processes.append(p)

    def parent_signal_handler(signum: int, frame: FrameType | None) -> None:
        logger.info(f"Parent received signal {signum}, terminating workers")
        for p in processes:
            if p.is_alive():
                p.terminate()

    signal.signal(signal.SIGTERM, parent_signal_handler)
    signal.signal(signal.SIGINT, parent_signal_handler)

    for p in processes:
        p.join()

    logger.info("All workers terminated")


if __name__ == "__main__":
    main()
