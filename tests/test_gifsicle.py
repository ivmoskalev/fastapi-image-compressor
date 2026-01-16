import os
import shutil
import tempfile
from typing import Any

import pytest
from PIL import Image

from image_service.gifsicle import GifsicleNotFoundError, validate_gifsicle

GIFSICLE_AVAILABLE = shutil.which("gifsicle") is not None


def test_validate_gifsicle_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "image_service.gifsicle.subprocess.run",
        lambda *args, **kwargs: type("Result", (), {"returncode": 0})(),
    )
    validate_gifsicle()


def test_validate_gifsicle_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_not_found(*args: Any, **kwargs: Any) -> None:
        raise FileNotFoundError()

    monkeypatch.setattr("image_service.gifsicle.subprocess.run", raise_not_found)

    with pytest.raises(GifsicleNotFoundError, match="gifsicle binary not found"):
        validate_gifsicle()


def test_validate_gifsicle_non_zero_returncode(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test when gifsicle binary returns non-zero exit code."""
    monkeypatch.setattr(
        "image_service.gifsicle.subprocess.run",
        lambda *args, **kwargs: type("Result", (), {"returncode": 1})(),
    )
    with pytest.raises(GifsicleNotFoundError, match="gifsicle binary not found or not working"):
        validate_gifsicle()


@pytest.mark.skipif(not GIFSICLE_AVAILABLE, reason="gifsicle binary not available")
def test_process_gif_resizes_and_optimizes() -> None:
    from image_service.gifsicle import process_gif

    input_path = "test_images/gifs-on-cli.gif"
    original_size = os.path.getsize(input_path)

    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = process_gif(
            input_path=input_path,
            output_dir=tmpdir,
            job_id="test-job",
            max_width=640,
            max_height=640,
            lossy=30,
        )

        assert output_path == os.path.join(tmpdir, "test-job.gif")
        assert os.path.exists(output_path)

        with Image.open(output_path) as img:
            assert img.format == "GIF"
            assert img.size[0] <= 640
            assert img.size[1] <= 640
            assert getattr(img, "is_animated", False)

        output_size = os.path.getsize(output_path)
        assert output_size < original_size


@pytest.mark.skipif(not GIFSICLE_AVAILABLE, reason="gifsicle binary not available")
def test_process_gif_preserves_small_gif() -> None:
    from image_service.gifsicle import process_gif

    input_path = "test_images/dancing-banana.gif"

    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = process_gif(
            input_path=input_path,
            output_dir=tmpdir,
            job_id="small-gif",
            max_width=640,
            max_height=640,
            lossy=30,
        )

        with Image.open(output_path) as img:
            assert img.size == (365, 360)
            assert getattr(img, "n_frames", 1) == 8
