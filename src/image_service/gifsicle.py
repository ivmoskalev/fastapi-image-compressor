import subprocess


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
