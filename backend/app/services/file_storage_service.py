
import shutil
import uuid
from pathlib import Path

from app.core.config import settings


class FileStorageService:

    def __init__(self):
        self.storage_root = settings.STORAGE_DIR
        self.storage_root.mkdir(parents=True, exist_ok=True)

    def create_job(self) -> tuple[str, Path]:
        job_id = uuid.uuid4().hex
        job_dir = self.storage_root / job_id
        job_dir.mkdir(parents=True, exist_ok=False)

        return job_id, job_dir

    @staticmethod
    def save_upload(
        upload_file,
        destination: Path,
        max_bytes: int,
    ) -> int:
        """
        Save an uploaded file in chunks and enforce a size limit.
        Returns the saved file size in bytes.
        """

        destination.parent.mkdir(parents=True, exist_ok=True)
        total_bytes = 0

        try:
            with destination.open("wb") as output:
                while True:
                    chunk = upload_file.file.read(1024 * 1024)

                    if not chunk:
                        break

                    total_bytes += len(chunk)

                    if total_bytes > max_bytes:
                        raise ValueError(
                            "Uploaded file exceeds the allowed size limit."
                        )

                    output.write(chunk)

            return total_bytes

        except Exception:
            destination.unlink(missing_ok=True)
            raise

    @staticmethod
    def get_job_dir(job_id: str) -> Path:
        if (
            not job_id
            or not all(
                char in "0123456789abcdef"
                for char in job_id.lower()
            )
        ):
            raise ValueError("Invalid job ID.")

        job_dir = settings.STORAGE_DIR / job_id

        if not job_dir.is_dir():
            raise FileNotFoundError("Job not found.")

        return job_dir

    @staticmethod
    def delete_job(job_dir: Path) -> None:
        if job_dir.exists() and job_dir.is_dir():
            shutil.rmtree(job_dir)
