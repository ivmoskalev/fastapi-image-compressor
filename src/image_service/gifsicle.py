import os
import subprocess
from pathlib import Path


class GifsicleNotFoundError(RuntimeError):
    pass


def validate_gifsicle() -> None:
    try:
        result = subprocess.run(
            ["gifsicle", "--version"],
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise GifsicleNotFoundError("gifsicle binary not found or not working")
    except FileNotFoundError:
        raise GifsicleNotFoundError(
            "gifsicle binary not found. Install with: apt-get install gifsicle"
        ) from None


def process_gif(
    input_path: str,
    output_dir: str,
    job_id: str,
    max_width: int,
    max_height: int,
    lossy: int,
) -> str:
    """Process a GIF by resizing and optimizing it using gifsicle.

    Args:
        input_path: Path to the input GIF file.
        output_dir: Directory where the output GIF will be saved.
        job_id: Job identifier used for the output filename.
        max_width: Maximum width in pixels.
        max_height: Maximum height in pixels.
        lossy: Lossy compression level (0-100).

    Returns:
        Path to the output GIF file.

    Raises:
        RuntimeError: If gifsicle processing fails.
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    output_path = os.path.join(output_dir, f"{job_id}.gif")
    tmp_path = output_path + ".tmp"

    cmd = [
        "gifsicle",
        "--resize-fit",
        f"{max_width}x{max_height}",
        f"--lossy={lossy}",
        "--optimize=3",
        "--output",
        tmp_path,
        input_path,
    ]

    result = subprocess.run(cmd, capture_output=True, check=False)

    if result.returncode != 0:
        raise RuntimeError(f"gifsicle failed: {result.stderr.decode()}")

    os.replace(tmp_path, output_path)

    return output_path
