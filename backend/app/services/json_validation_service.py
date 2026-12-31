
from typing import Any


class JSONValidationError(ValueError):
    """Raised when the split instruction JSON is invalid."""


def validate_split_json(
    data: dict[str, Any],
    pdf_page_count: int,
) -> dict[str, Any]:
    """
    Validate split instructions and calculate physical PDF page ranges.

    The first row's source_page_no is the common reference point
    for every row.

    actual_pdf_page = source_page_no + logical_page_no - 1

    Returns a dictionary compatible with pdf_splitter.py.
    """

    if not isinstance(data, dict):
        raise JSONValidationError("JSON root must be an object.")

    rows = data.get("rows")

    if not isinstance(rows, list) or not rows:
        raise JSONValidationError(
            "JSON must contain a non-empty 'rows' array."
        )

    if (
        not isinstance(pdf_page_count, int)
        or isinstance(pdf_page_count, bool)
        or pdf_page_count <= 0
    ):
        raise JSONValidationError("Invalid PDF page count.")

    first_row = rows[0]

    if not isinstance(first_row, dict):
        raise JSONValidationError("First row must be an object.")

    source_page_no = first_row.get("source_page_no")

    if (
        not isinstance(source_page_no, int)
        or isinstance(source_page_no, bool)
        or source_page_no <= 0
    ):
        raise JSONValidationError(
            "First row must contain a valid positive source_page_no."
        )

    validated_rows = []
    used_row_numbers = set()

    for index, row in enumerate(rows, start=1):

        if not isinstance(row, dict):
            raise JSONValidationError(
                f"Row at position {index} must be an object."
            )

        row_no = row.get("row_no")

        if (
            not isinstance(row_no, int)
            or isinstance(row_no, bool)
            or row_no <= 0
        ):
            raise JSONValidationError(
                f"Invalid row_no at position {index}."
            )

        if row_no in used_row_numbers:
            raise JSONValidationError(
                f"Duplicate row_no found: {row_no}."
            )

        used_row_numbers.add(row_no)

        page_from = row.get("page_from")
        page_to = row.get("page_to")

        for field_name, value in (
            ("page_from", page_from),
            ("page_to", page_to),
        ):
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value <= 0
            ):
                raise JSONValidationError(
                    f"Row {row_no}: {field_name} "
                    "must be a positive integer."
                )

        if page_from > page_to:
            raise JSONValidationError(
                f"Row {row_no}: page_from cannot be greater than page_to."
            )

        # Filename comes from the top-level description key.
        description = row.get("description")

        if not isinstance(description, str) or not description.strip():
            raise JSONValidationError(
                f"Row {row_no}: missing or invalid description."
            )

        description = description.strip()

        # Annexure number is optional.
        annexure_no = row.get("annexure_no")

        if annexure_no is not None and not isinstance(annexure_no, str):
            raise JSONValidationError(
                f"Row {row_no}: annexure_no must be a string or null."
            )

        # Use the first row's source_page_no for every row.
        actual_start_page = source_page_no + page_from - 1
        actual_end_page = source_page_no + page_to - 1

        if actual_start_page > pdf_page_count:
            raise JSONValidationError(
                f"Row {row_no}: starting physical page "
                f"{actual_start_page} exceeds PDF page count "
                f"{pdf_page_count}."
            )

        if actual_end_page > pdf_page_count:
            raise JSONValidationError(
                f"Row {row_no}: ending physical page "
                f"{actual_end_page} exceeds PDF page count "
                f"{pdf_page_count}."
            )

        validated_rows.append({
            **row,
            "row_no": row_no,
            "description": description,
            "annexure_no": annexure_no,
            "page_from": page_from,
            "page_to": page_to,
            "actual_start_page": actual_start_page,
            "actual_end_page": actual_end_page,
            "total_pages": actual_end_page - actual_start_page + 1,
        })

    # IMPORTANT:
    # Return a dictionary because the upload and process APIs
    # access validated_data["rows"], ["source_page_no"], etc.
    return {
        "source_page_no": source_page_no,
        "pdf_page_count": pdf_page_count,
        "total_rows": len(validated_rows),
        "rows": validated_rows,
    }
