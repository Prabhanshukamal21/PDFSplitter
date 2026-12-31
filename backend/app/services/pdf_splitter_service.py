
from collections import Counter
from pathlib import Path
import re

import pymupdf


def _safe_filename(value: str) -> str:
    """
    Preserve Unicode characters, including Hindi.
    Replace characters invalid in Windows/Linux filenames.
    """

    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", value)
    value = re.sub(r"\s+", " ", value).strip()
    value = value.strip(". ")

    return value or "UNNAMED_DOCUMENT"


def _build_output_filenames(rows: list[dict]) -> list[str]:
    """
    Generate output filenames using the top-level description
    and optional annexure_no.

    doc_type.docdesc is no longer used.

    If multiple rows resolve to the same base filename,
    append their respective row_no.
    """

    base_names = []

    for row in rows:

        description = row.get("description")

        if not isinstance(description, str) or not description.strip():
            raise ValueError(
                f"Invalid or missing description in row {row.get('row_no')}."
            )

        description = description.strip()

        annexure_no = row.get("annexure_no")

        if annexure_no is not None:
            if not isinstance(annexure_no, str):
                raise ValueError(
                    f"Invalid annexure_no in row {row.get('row_no')}."
                )

            annexure_no = annexure_no.strip()

        if annexure_no:
            base_name = f"{description}_{annexure_no}"
        else:
            base_name = description

        base_names.append(_safe_filename(base_name))

    # Windows filenames are case-insensitive.
    counts = Counter(name.casefold() for name in base_names)

    filenames = []
    used_names = set()

    for row, base_name in zip(rows, base_names):

        if counts[base_name.casefold()] > 1:
            filename = f"{base_name}_{row['row_no']}.pdf"
        else:
            filename = f"{base_name}.pdf"

        # Prevent collisions with other generated filenames.
        stem = Path(filename).stem
        candidate = filename
        suffix = 1

        while candidate.casefold() in used_names:
            candidate = f"{stem}_{row['row_no']}_{suffix}.pdf"
            suffix += 1

        used_names.add(candidate.casefold())
        filenames.append(candidate)

    return filenames


def split_pdf(
    source_pdf_path: str | Path,
    validated_data: dict,
    output_dir: str | Path,
) -> list[dict]:
    """
    Split the original PDF according to validated physical page ranges.

    Input page numbers are 1-based.
    PyMuPDF uses 0-based page indices.
    Its to_page argument is inclusive.
    """

    source_pdf_path = Path(source_pdf_path)
    output_dir = Path(output_dir)

    if not source_pdf_path.exists():
        raise FileNotFoundError(
            f"Source PDF not found: {source_pdf_path}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    rows = validated_data["rows"]
    filenames = _build_output_filenames(rows)

    results = []

    with pymupdf.open(source_pdf_path) as source_pdf:

        if source_pdf.page_count != validated_data["pdf_page_count"]:
            raise ValueError(
                "PDF page count changed after JSON validation."
            )

        for row, filename in zip(rows, filenames):

            actual_start = row["actual_start_page"]
            actual_end = row["actual_end_page"]

            if (
                actual_start < 1
                or actual_end < actual_start
                or actual_end > source_pdf.page_count
            ):
                raise ValueError(
                    f"Invalid page range for row {row['row_no']}: "
                    f"{actual_start}-{actual_end}."
                )

            # Convert physical PDF pages to 0-based indices.
            start_index = actual_start - 1
            end_index = actual_end - 1

            output_path = output_dir / filename

            output_pdf = pymupdf.open()

            try:
                output_pdf.insert_pdf(
                    source_pdf,
                    from_page=start_index,
                    to_page=end_index,
                )

                expected_pages = actual_end - actual_start + 1

                if output_pdf.page_count != expected_pages:
                    raise ValueError(
                        f"Page count mismatch for row {row['row_no']}: "
                        f"expected {expected_pages}, "
                        f"got {output_pdf.page_count}."
                    )

                output_pdf.save(
                    output_path,
                    garbage=4,
                    deflate=True,
                )

            finally:
                output_pdf.close()

            results.append({
                "row_no": row["row_no"],
                "filename": filename,
                "file_path": str(output_path),
                "actual_start_page": actual_start,
                "actual_end_page": actual_end,
                "total_pages": expected_pages,
            })

    return results
