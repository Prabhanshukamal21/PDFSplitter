
from pydantic import BaseModel


class SplitRowPreview(BaseModel):
    row_no: int
    filename: str
    page_from: int
    page_to: int
    actual_start_page: int
    actual_end_page: int
    total_pages: int


class UploadResponse(BaseModel):
    job_id: str
    message: str
    pdf_filename: str
    json_filename: str
    source_page_no: int
    pdf_page_count: int
    total_rows: int
    rows: list[SplitRowPreview]


class PreviewResponse(BaseModel):
    job_id: str
    source_page_no: int
    pdf_page_count: int
    total_rows: int
    rows: list[SplitRowPreview]


class SplitFileResponse(BaseModel):
    row_no: int
    filename: str
    total_pages: int
    download_url: str


class ProcessResponse(BaseModel):
    job_id: str
    status: str
    total_files: int
    files: list[SplitFileResponse]
    zip_download_url: str
