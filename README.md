# PDFSplitter

PDFSplitter is a locally running web application that splits a PDF document into multiple PDF files using page-range instructions provided in a JSON file.

The application is built with **FastAPI**, **Python**, and **PyMuPDF** on the backend, with a **React + TypeScript + Vite** frontend.

## Features

- Upload an original PDF file and a JSON instruction file.
- Validate the JSON instructions and the requested page ranges against the uploaded PDF.
- Use the `source_page_no` value from the first JSON row as the common reference page for all rows.
- Calculate physical PDF pages from the logical `page_from` and `page_to` values.
- Split the original PDF into separate PDF files according to the validated ranges.
- Generate output filenames from each row's top-level `description` field.
- Preserve Unicode characters, including Hindi, in output filenames.
- Handle duplicate output names by adding the corresponding `row_no`.
- Package the generated PDF files into a ZIP archive.
- Keep the original uploaded PDF unchanged.

## Technology Stack

### Backend
- Python
- FastAPI
- PyMuPDF
- Pydantic
- Uvicorn
- Python Multipart

### Frontend
- React
- TypeScript
- Vite

## Project Structure

```text
PDFSplitter/
├── backend/
│   └── app/
│       ├── api/
│       │   └── v1/
│       │       └── pdf_splitter.py
│       ├── core/
│       │   └── config.py
│       ├── schemas/
│       │   └── pdf_splitter.py
│       ├── services/
│       │   ├── archive_service.py
│       │   ├── file_storage_service.py
│       │   ├── json_validation_service.py
│       │   └── pdf_splitter_service.py
│       ├── utils/
│       │   └── file_utils.py
│       ├── main.py
│       └── ...
├── frontend/
│   └── ...
├── .gitignore
└── README.md
```

## How PDF Page Ranges Are Calculated

The first row's `source_page_no` is used as the common reference page.

For every row:

```text
actual_start_page = source_page_no + page_from - 1
actual_end_page   = source_page_no + page_to - 1
```

The page numbers in the JSON instructions are 1-based. PyMuPDF page indices are 0-based, so the backend converts the calculated physical page numbers before extracting pages.

For example, if the first row has `source_page_no` equal to `5`, a row with `page_from` equal to `2` and `page_to` equal to `4` refers to physical PDF pages `6` through `8`.

## Output Filename Rules

- The output filename is based on the row's top-level `description` value.
- If `annexure_no` is provided, it is appended to the description.
- Characters that are invalid in filenames are replaced safely.
- Unicode characters are preserved.
- If multiple rows produce the same filename, the row number is appended to distinguish them.

Examples:

```text
DOCUMENTS.pdf
ANNEXURE_A-1.pdf
LIST OF DOCUMENTS_2.pdf
```

## Run Locally

### Requirements

- Python installed
- Node.js and npm installed

### 1. Clone the repository

```powershell
git clone https://github.com/YOUR_USERNAME/PDFSplitter.git
cd PDFSplitter
```

### 2. Set up the backend

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the backend dependencies:

```powershell
pip install fastapi uvicorn pymupdf pydantic pydantic-settings python-multipart
```

Start the backend from the project root:

```powershell
uvicorn app.main:app --app-dir backend --reload --port 8000
```

The backend health endpoint is:

```text
http://localhost:8000/health
```

### 3. Run the frontend

From a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Vite prints the local frontend URL when the development server starts. The default URL is:

```text
http://localhost:5173/
```

## API Documentation

FastAPI provides interactive API documentation at:

```text
http://localhost:8000/docs
```

The backend includes these routes:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Backend health check |
| `GET` | `/api/v1/pdf-split/health` | PDF splitter service health check |
| `POST` | `/api/v1/pdf-split/upload` | Upload the PDF and JSON instruction files and validate the split instructions |

The PDF splitter API also provides processing and download endpoints documented in Swagger UI.

## Local Processing and Storage

PDF processing is performed by the local backend using PyMuPDF. The application does not require a cloud PDF-processing service or an external PDF API.

Uploaded files and generated outputs are stored by the backend in its configured local storage directory.
