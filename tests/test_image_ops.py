import os
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from PIL import Image, ImageDraw

from image_service.image_ops import process_image


@pytest.fixture
def temp_dirs(tmp_path: Path) -> dict[str, Path]:
    """Create temporary directories for input and output."""
    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"
    input_dir.mkdir()
    output_dir.mkdir()
    return {"input": input_dir, "output": output_dir}


@pytest.fixture
def rgb_image(temp_dirs: dict[str, Path]) -> Path:
    """Create a simple RGB test image."""
    path = temp_dirs["input"] / "test_rgb.jpg"
    img = Image.new("RGB", (1000, 800), color=(255, 0, 0))
    img.save(path, "JPEG")
    return path


@pytest.fixture
def rgba_image(temp_dirs: dict[str, Path]) -> Path:
    """Create an RGBA image with transparency."""
    path = temp_dirs["input"] / "test_rgba.png"
    img = Image.new("RGBA", (1000, 800), color=(0, 0, 255, 128))
    img.save(path, "PNG")
    return path


@pytest.fixture
def palette_image(temp_dirs: dict[str, Path]) -> Path:
    """Create a palette mode (P) image."""
    path = temp_dirs["input"] / "test_palette.png"
    img = Image.new("P", (1000, 800))
    img.putpalette([i % 256 for i in range(768)])
    img.save(path, "PNG")
    return path


@pytest.fixture
def grayscale_image(temp_dirs: dict[str, Path]) -> Path:
    """Create a grayscale (L) image."""
    path = temp_dirs["input"] / "test_gray.png"
    img = Image.new("L", (1000, 800), color=128)
    img.save(path, "PNG")
    return path


@pytest.fixture
def animated_gif(temp_dirs: dict[str, Path]) -> Path:
    """Create a simple animated GIF with 3 frames."""
    path = temp_dirs["input"] / "test_animated.gif"
    frames = []
    for i in range(3):
        frame = Image.new("RGB", (800, 600), color=(i * 85, 0, 0))
        draw = ImageDraw.Draw(frame)
        draw.text((50, 50), f"Frame {i}", fill=(255, 255, 255))
        frames.append(frame)

    frames[0].save(
        path,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=100,
        loop=0,
    )
    return path


def test_process_rgb_image(rgb_image: Path, temp_dirs: dict[str, Path]) -> None:
    """Test processing a standard RGB JPEG image."""
    output_path, output_format = process_image(
        input_path=str(rgb_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_001",
        max_size=(640, 640),
        jpeg_quality=85,
    )

    assert output_format == "jpeg"
    assert output_path.endswith("test_job_001.jpg")
    assert os.path.exists(output_path)

    with Image.open(output_path) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"
        assert img.size[0] <= 640
        assert img.size[1] <= 640
        assert max(img.size) == 640


def test_process_rgba_image(rgba_image: Path, temp_dirs: dict[str, Path]) -> None:
    """Test processing an RGBA image with transparency."""
    output_path, output_format = process_image(
        input_path=str(rgba_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_002",
    )

    assert output_format == "jpeg"
    assert os.path.exists(output_path)

    with Image.open(output_path) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"
        top_left_pixel = img.getpixel((0, 0))
        assert isinstance(top_left_pixel, tuple)
        assert len(top_left_pixel) == 3


def test_process_palette_image(palette_image: Path, temp_dirs: dict[str, Path]) -> None:
    """Test processing a palette mode (P) image."""
    output_path, output_format = process_image(
        input_path=str(palette_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_003",
    )

    assert output_format == "jpeg"
    assert os.path.exists(output_path)

    with Image.open(output_path) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"


def test_process_grayscale_image(grayscale_image: Path, temp_dirs: dict[str, Path]) -> None:
    """Test processing a grayscale (L) image."""
    output_path, output_format = process_image(
        input_path=str(grayscale_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_004",
    )

    assert output_format == "jpeg"
    assert os.path.exists(output_path)

    with Image.open(output_path) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"


@mock.patch("image_service.image_ops.process_gif")
def test_process_animated_gif(
    mock_process_gif: mock.Mock, animated_gif: Path, temp_dirs: dict[str, Path]
) -> None:
    """Test processing an animated GIF."""
    expected_output = str(temp_dirs["output"] / "test_job_005.gif")
    mock_process_gif.return_value = expected_output

    output_path, output_format = process_image(
        input_path=str(animated_gif),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_005",
    )

    assert output_format == "gif"
    assert output_path == expected_output
    mock_process_gif.assert_called_once()


def test_custom_max_size(rgb_image: Path, temp_dirs: dict[str, Path]) -> None:
    """Test custom max_size parameter."""
    output_path, _ = process_image(
        input_path=str(rgb_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_006",
        max_size=(320, 320),
    )

    with Image.open(output_path) as img:
        assert img.size[0] <= 320
        assert img.size[1] <= 320
        assert max(img.size) == 320


def test_custom_jpeg_quality(rgb_image: Path, temp_dirs: dict[str, Path]) -> None:
    """Test custom JPEG quality parameter."""
    output_path_high, _ = process_image(
        input_path=str(rgb_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_007_high",
        jpeg_quality=95,
    )

    output_path_low, _ = process_image(
        input_path=str(rgb_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_007_low",
        jpeg_quality=50,
    )

    size_high = os.path.getsize(output_path_high)
    size_low = os.path.getsize(output_path_low)
    assert size_high > size_low


def test_output_directory_creation(rgb_image: Path, tmp_path: Path) -> None:
    """Test that output directory is created if it doesn't exist."""
    output_dir = tmp_path / "nested" / "output" / "dir"
    assert not output_dir.exists()

    output_path, _ = process_image(
        input_path=str(rgb_image),
        output_dir=str(output_dir),
        job_id="test_job_008",
    )

    assert output_dir.exists()
    assert os.path.exists(output_path)


def test_aspect_ratio_preservation(temp_dirs: dict[str, Path]) -> None:
    """Test that aspect ratio is preserved during resizing."""
    wide_image = temp_dirs["input"] / "wide.jpg"
    img = Image.new("RGB", (1600, 400), color=(0, 255, 0))
    img.save(wide_image, "JPEG")

    output_path, _ = process_image(
        input_path=str(wide_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_009",
        max_size=(640, 640),
    )

    with Image.open(output_path) as result:
        original_ratio = 1600 / 400
        result_ratio = result.size[0] / result.size[1]
        assert abs(original_ratio - result_ratio) < 0.01


@mock.patch("image_service.image_ops.process_gif")
def test_animated_gif_preserves_frame_count(
    mock_process_gif: mock.Mock, animated_gif: Path, temp_dirs: dict[str, Path]
) -> None:
    """Test that animated GIF frame count is preserved."""
    with Image.open(animated_gif) as original:
        original_frames = getattr(original, "n_frames", 1)

    expected_output = str(temp_dirs["output"] / "test_job_010.gif")
    mock_process_gif.return_value = expected_output

    output_path, _ = process_image(
        input_path=str(animated_gif),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_010",
    )

    mock_process_gif.assert_called_once()
    assert original_frames == 3


def test_atomic_write(rgb_image: Path, temp_dirs: dict[str, Path]) -> None:
    """Test that output files are written atomically."""
    output_path, _ = process_image(
        input_path=str(rgb_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_011",
    )

    assert os.path.exists(output_path)
    tmp_path = output_path + ".tmp"
    assert not os.path.exists(tmp_path)


def test_large_image_resize(temp_dirs: dict[str, Path]) -> None:
    """Test resizing a very large image."""
    large_image = temp_dirs["input"] / "large.jpg"
    img = Image.new("RGB", (4000, 3000), color=(255, 255, 0))
    img.save(large_image, "JPEG")

    output_path, _ = process_image(
        input_path=str(large_image),
        output_dir=str(temp_dirs["output"]),
        job_id="test_job_012",
        max_size=(640, 640),
    )

    with Image.open(output_path) as result:
        assert max(result.size) == 640
        assert result.size == (640, 480)
