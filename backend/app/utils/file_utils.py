
import re
from pathlib import Path


def safe_filename(filename: str) -> str:
    """
    Sanitize uploaded filenames while preserving Unicode.
    """

    filename = Path(filename).name

    filename = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        "_",
        filename,
    )

    filename = filename.strip(". ")

    return filename or "uploaded_file"


def validate_pdf_extension(filename: str) -> bool:
    return Path(filename).suffix.lower() == ".pdf"


def validate_json_extension(filename: str) -> bool:
    return Path(filename).suffix.lower() == ".json"
