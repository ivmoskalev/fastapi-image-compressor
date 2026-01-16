import pytest

from image_service.config import Settings


def test_gif_settings_defaults() -> None:
    s = Settings(
        kafka_bootstrap_servers="localhost:9092",
        redis_url="redis://localhost:6379/0",
    )
    assert s.gif_lossy == 30
    assert s.gif_max_width == 640
    assert s.gif_max_height == 640


def test_gif_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIF_LOSSY", "50")
    monkeypatch.setenv("GIF_MAX_WIDTH", "800")
    monkeypatch.setenv("GIF_MAX_HEIGHT", "600")

    s = Settings(
        kafka_bootstrap_servers="localhost:9092",
        redis_url="redis://localhost:6379/0",
    )
    assert s.gif_lossy == 50
    assert s.gif_max_width == 800
    assert s.gif_max_height == 600
