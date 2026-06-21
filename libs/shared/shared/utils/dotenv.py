from pathlib import Path


def find_dotenv() -> Path:
    """Walk up from this file's location to find the nearest .env file."""
    current = Path(__file__).resolve().parent
    for directory in [current, *current.parents]:
        candidate = directory / ".env"
        if candidate.exists():
            return candidate
    return Path(".env")
