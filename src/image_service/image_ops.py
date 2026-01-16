import os
from pathlib import Path
from typing import Literal

from PIL import Image, ImageOps

from image_service.config import settings
from image_service.gifsicle import process_gif


def process_image(
    input_path: str,
    output_dir: str,
    job_id: str,
    max_size: tuple[int, int] = (640, 640),
    jpeg_quality: int = 85,
) -> tuple[str, Literal["jpeg", "gif"]]:
    """
    Process an image file and return (output_path, output_format).

    Animated GIFs are processed with gifsicle.
    All other images are converted to JPEG.
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    with Image.open(input_path) as img:
        is_animated_gif = img.format == "GIF" and getattr(img, "is_animated", False)

        if is_animated_gif:
            output_path = process_gif(
                input_path=input_path,
                output_dir=output_dir,
                job_id=job_id,
                max_width=settings.gif_max_width,
                max_height=settings.gif_max_height,
                lossy=settings.gif_lossy,
            )
            return output_path, "gif"
        else:
            return _process_static_image(img, output_dir, job_id, max_size, jpeg_quality)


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
