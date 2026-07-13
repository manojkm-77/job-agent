import os
import uuid
from pathlib import Path
from ..core.config import settings

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def save_upload_file(file_bytes: bytes, filename: str, file_type: str) -> str:
    ext = file_type.lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    file_path = UPLOAD_DIR / unique_name
    with open(file_path, "wb") as f:
        f.write(file_bytes)
    return str(file_path)
