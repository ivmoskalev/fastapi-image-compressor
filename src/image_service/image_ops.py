import os
from pathlib import Path
from typing import Literal

from PIL import Image, ImageOps, ImageSequence


def process_image(
    input_path: str,
    output_dir: str,
    job_id: str,
    max_size: tuple[int, int] = (640, 640),
    jpeg_quality: int = 85,
) -> tuple[str, Literal["jpeg", "gif"]]:
    """
    Process an image file and return (output_path, output_format).

    Animated GIFs are resized and saved as GIF.
    All other images are converted to JPEG.
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    with Image.open(input_path) as img:
        is_animated_gif = img.format == "GIF" and getattr(img, "is_animated", False)

        if is_animated_gif:
            return _process_animated_gif(img, output_dir, job_id, max_size)
        else:
            return _process_static_image(img, output_dir, job_id, max_size, jpeg_quality)


def _process_animated_gif(
    img: Image.Image,
    output_dir: str,
    job_id: str,
    max_size: tuple[int, int],
) -> tuple[str, Literal["gif"]]:
    frames = []
    durations = []

    for frame in ImageSequence.Iterator(img):
        frame_copy = frame.copy()
        frame_copy.thumbnail(max_size, Image.Resampling.LANCZOS)
        frames.append(frame_copy)
        durations.append(frame.info.get("duration", 100))

    output_path = os.path.join(output_dir, f"{job_id}.gif")
    tmp_path = output_path + ".tmp"

    frames[0].save(
        tmp_path,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=img.info.get("loop", 0),
        optimize=True,
    )
    os.replace(tmp_path, output_path)

    return output_path, "gif"


def _process_static_image(
    img: Image.Image,
    output_dir: str,
    job_id: str,
    max_size: tuple[int, int],
    jpeg_quality: int,
) -> tuple[str, Literal["jpeg"]]:
    img = ImageOps.exif_transpose(img)

    if img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
        img = background
    elif img.mode != "RGB":
        img = img.convert("RGB")

    img.thumbnail(max_size, Image.Resampling.LANCZOS)

    output_path = os.path.join(output_dir, f"{job_id}.jpg")
    tmp_path = output_path + ".tmp"

    img.save(
        tmp_path,
        format="JPEG",
        quality=jpeg_quality,
        optimize=True,
        progressive=True,
    )
    os.replace(tmp_path, output_path)

    return output_path, "jpeg"
