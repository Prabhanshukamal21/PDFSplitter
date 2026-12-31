
import json
import shutil
from pathlib import Path
from urllib.parse import quote

import pymupdf

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.core.config import settings
from app.schemas.pdf_splitter import (
    UploadResponse,
    SplitRowPreview,
    ProcessResponse,
)
from app.services.file_storage_service import FileStorageService
from app.services.json_validation_service import (
    validate_split_json,
    JSONValidationError,
)
from app.services.pdf_splitter_service import (
    split_pdf,
    _build_output_filenames,
)
from app.services.archive_service import create_zip
from app.utils.file_utils import (
    safe_filename,
    validate_pdf_extension,
    validate_json_extension,
)


router = APIRouter()
storage = FileStorageService()


@router.get("/health")
def pdf_split_health():
    return {
        "ok": True,
        "service": "pdf-splitter",
    }


@router.post("/upload", response_model=UploadResponse)
async def upload_files(
    pdf_file: UploadFile = File(...),
    json_file: UploadFile = File(...),
):
    """
    Upload original PDF and JSON instructions.

    Preserve original uploaded filenames.
    Validate files and return split preview.
    """

    pdf_filename = safe_filename(pdf_file.filename or "")
    json_filename = safe_filename(json_file.filename or "")

    if not validate_pdf_extension(pdf_filename):
        raise HTTPException(
            status_code=400,
            detail="The first file must have a .pdf extension.",
        )

    if not validate_json_extension(json_filename):
        raise HTTPException(
            status_code=400,
            detail="The second file must have a .json extension.",
        )

    if pdf_filename.casefold() == json_filename.casefold():
        raise HTTPException(
            status_code=400,
            detail="PDF and JSON filenames must be different.",
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    job_id = None
    job_dir = None

    try:
        job_id, job_dir = storage.create_job()

        # Preserve original uploaded filenames.
        original_pdf_path = job_dir / pdf_filename
        instructions_path = job_dir / json_filename

        # Save uploaded files.
        storage.save_upload(
            pdf_file,
            original_pdf_path,
            max_bytes,
        )

        storage.save_upload(
            json_file,
            instructions_path,
            max_bytes,
        )

        # Save metadata for future processing.
        metadata = {
            "job_id": job_id,
            "pdf_filename": pdf_filename,
            "json_filename": json_filename,
        }

        (job_dir / "job_metadata.json").write_text(
            json.dumps(
                metadata,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        # Parse JSON instructions.
        try:
            json_data = json.loads(
                instructions_path.read_text(
                    encoding="utf-8-sig"
                )
            )

        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400,
                detail="JSON file must use UTF-8 encoding.",
            )

        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid JSON file: {exc.msg}.",
            )

        # Validate PDF.
        try:
            with pymupdf.open(original_pdf_path) as pdf:

                if pdf.needs_pass:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            "Password-protected PDFs "
                            "are not supported."
                        ),
                    )

                pdf_page_count = pdf.page_count

                if pdf_page_count <= 0:
                    raise HTTPException(
                        status_code=400,
                        detail="Uploaded PDF contains no pages.",
                    )

        except HTTPException:
            raise

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Uploaded PDF is invalid or cannot be opened.",
            )

        # Validate JSON and calculate physical page ranges.
        validated_data = validate_split_json(
            json_data,
            pdf_page_count,
        )

        filenames = _build_output_filenames(
            validated_data["rows"]
        )

        # Generate preview rows.
        preview_rows = []

        for row, filename in zip(
            validated_data["rows"],
            filenames,
        ):
            preview_rows.append(
                SplitRowPreview(
                    row_no=row["row_no"],
                    filename=filename,
                    page_from=row["page_from"],
                    page_to=row["page_to"],
                    actual_start_page=row["actual_start_page"],
                    actual_end_page=row["actual_end_page"],
                    total_pages=(
                        row["actual_end_page"]
                        - row["actual_start_page"]
                        + 1
                    ),
                )
            )

        return UploadResponse(
            job_id=job_id,
            message="Files uploaded and validated successfully.",
            pdf_filename=pdf_filename,
            json_filename=json_filename,
            source_page_no=validated_data["source_page_no"],
            pdf_page_count=pdf_page_count,
            total_rows=validated_data["total_rows"],
            rows=preview_rows,
        )

    except HTTPException:
        if job_dir is not None:
            storage.delete_job(job_dir)
        raise

    except JSONValidationError as exc:
        if job_dir is not None:
            storage.delete_job(job_dir)

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except ValueError as exc:
        if job_dir is not None:
            storage.delete_job(job_dir)

        raise HTTPException(
            status_code=413,
            detail=str(exc),
        )

    except Exception:
        if job_dir is not None:
            storage.delete_job(job_dir)

        raise HTTPException(
            status_code=500,
            detail=(
                "An unexpected error occurred "
                "while uploading files."
            ),
        )

    finally:
        await pdf_file.close()
        await json_file.close()


@router.post(
    "/{job_id}/process",
    response_model=ProcessResponse,
)
def process_pdf(job_id: str):
    """
    Generate individual PDFs and ZIP archive.
    """

    try:
        job_dir = storage.get_job_dir(job_id)

    except (ValueError, FileNotFoundError):
        raise HTTPException(
            status_code=404,
            detail="Upload job not found.",
        )

    metadata_path = job_dir / "job_metadata.json"

    if not metadata_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Job metadata not found. Please upload again.",
        )

    try:
        metadata = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

        pdf_filename = safe_filename(
            metadata["pdf_filename"]
        )

        json_filename = safe_filename(
            metadata["json_filename"]
        )

    except (json.JSONDecodeError, KeyError, TypeError):
        raise HTTPException(
            status_code=500,
            detail="Job metadata is invalid.",
        )

    original_pdf_path = job_dir / pdf_filename
    instructions_path = job_dir / json_filename

    if (
        not original_pdf_path.is_file()
        or not instructions_path.is_file()
    ):
        raise HTTPException(
            status_code=404,
            detail="Uploaded source files are missing.",
        )

    output_dir = job_dir / "outputs"
    zip_path = job_dir / "split_documents.zip"

    try:
        json_data = json.loads(
            instructions_path.read_text(
                encoding="utf-8-sig"
            )
        )

        with pymupdf.open(original_pdf_path) as pdf:

            if pdf.needs_pass:
                raise HTTPException(
                    status_code=400,
                    detail="Password-protected PDFs are not supported.",
                )

            validated_data = validate_split_json(
                json_data,
                pdf.page_count,
            )

        # Remove previous generated results.
        if output_dir.exists():
            shutil.rmtree(output_dir)

        zip_path.unlink(missing_ok=True)

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        # Split original PDF.
        results = split_pdf(
            source_pdf_path=original_pdf_path,
            validated_data=validated_data,
            output_dir=output_dir,
        )

        # Create ZIP archive.
        create_zip(
            source_dir=output_dir,
            zip_path=zip_path,
        )

        response_files = []

        for item in results:
            response_files.append({
                "row_no": item["row_no"],
                "filename": item["filename"],
                "total_pages": item["total_pages"],
                "download_url": (
                    f"/api/v1/pdf-split/{job_id}/files/"
                    f"{quote(item['filename'], safe='')}"
                ),
            })

        return ProcessResponse(
            job_id=job_id,
            status="completed",
            total_files=len(results),
            files=response_files,
            zip_download_url=(
                f"/api/v1/pdf-split/"
                f"{job_id}/download-zip"
            ),
        )

    except HTTPException:
        raise

    except JSONValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except Exception:
        if output_dir.exists():
            shutil.rmtree(output_dir)

        zip_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail=(
                "An unexpected error occurred "
                "while processing the PDF."
            ),
        )


@router.get(
    "/{job_id}/files/{filename}",
    response_class=FileResponse,
)
def download_split_file(
    job_id: str,
    filename: str,
):
    """Download an individual generated PDF."""

    try:
        job_dir = storage.get_job_dir(job_id)

    except (ValueError, FileNotFoundError):
        raise HTTPException(
            status_code=404,
            detail="Upload job not found.",
        )

    if (
        Path(filename).name != filename
        or not filename.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename.",
        )

    output_dir = job_dir / "outputs"
    file_path = (output_dir / filename).resolve()

    if (
        file_path.parent != output_dir.resolve()
        or not file_path.is_file()
    ):
        raise HTTPException(
            status_code=404,
            detail="Generated PDF not found.",
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=filename,
    )


@router.get(
    "/{job_id}/download-zip",
    response_class=FileResponse,
)
def download_zip(job_id: str):
    """Download all generated PDFs as a ZIP archive."""

    try:
        job_dir = storage.get_job_dir(job_id)

    except (ValueError, FileNotFoundError):
        raise HTTPException(
            status_code=404,
            detail="Upload job not found.",
        )

    zip_path = job_dir / "split_documents.zip"

    if not zip_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="ZIP archive not found. Process the PDF first.",
        )

    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename="split_documents.zip",
    )
