import pytest

from image_service.gifsicle import validate_gifsicle, GifsicleNotFoundError


def test_validate_gifsicle_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "image_service.gifsicle.subprocess.run",
        lambda *args, **kwargs: type("Result", (), {"returncode": 0})(),
    )
    validate_gifsicle()


def test_validate_gifsicle_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    def raise_not_found(*args, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr("image_service.gifsicle.subprocess.run", raise_not_found)

    with pytest.raises(GifsicleNotFoundError, match="gifsicle binary not found"):
        validate_gifsicle()
