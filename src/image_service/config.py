from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    kafka_bootstrap_servers: str = "kafka:9092"
    kafka_topic: str = "image.jobs"
    kafka_partitions: int = 16
    redis_url: str = "redis://redis:6379/0"
    data_dir: str = "/data"
    max_upload_mb: int = 10
    max_pixels: int = 50_000_000
    jpeg_quality: int = 85
    job_ttl_seconds: int = 3600
    gif_lossy: int = 30
    gif_max_width: int = 640
    gif_max_height: int = 640


settings = Settings()
