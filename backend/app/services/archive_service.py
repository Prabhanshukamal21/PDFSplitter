
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def create_zip(
    source_dir: str | Path,
    zip_path: str | Path,
) -> Path:
    """Create a ZIP containing all generated PDFs."""

    source_dir = Path(source_dir)
    zip_path = Path(zip_path)

    if not source_dir.is_dir():
        raise FileNotFoundError(
            "Output directory does not exist."
        )

    pdf_files = sorted(
        source_dir.glob("*.pdf"),
        key=lambda path: path.name.casefold(),
    )

    if not pdf_files:
        raise ValueError(
            "No split PDF files are available to archive."
        )

    zip_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with ZipFile(
        zip_path,
        "w",
        compression=ZIP_DEFLATED,
    ) as archive:

        for pdf_file in pdf_files:
            archive.write(
                pdf_file,
                arcname=pdf_file.name,
            )

    return zip_path
