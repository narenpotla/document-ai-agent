from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import get_engine
from patients import router as patients_router
from processor import MAX_BYTES, MAX_IMAGES, SUPPORTED_EXTENSIONS, process_uploads
from schemas import ExtractedData

app = FastAPI(title="Document AI Agent")
app.include_router(patients_router)


class PDFResult(BaseModel):
    total_pages: int
    pages: list[ExtractedData]


@app.get("/")
def home():
    return {"message": "Document AI Agent is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": app.title, "version": app.version}


@app.get("/health/db")
def database_health():
    """Check PostgreSQL without exposing connection details."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1")).scalar_one()
    except (SQLAlchemyError, RuntimeError, ValueError) as error:
        raise HTTPException(503, "Database unavailable.") from error
    return {"status": "connected"}


@app.post("/extract", response_model=PDFResult | ExtractedData)
def extract(file: list[UploadFile]):
    """Upload 1–3 images of one patient or one PDF. Max 10 MB each, 10 PDF pages."""
    if len(file) > MAX_IMAGES:
        raise HTTPException(422, "Select up to three images.")
    uploads = []
    for item in file:
        filename = item.filename or ""
        if Path(filename).suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise HTTPException(415, "Select a PNG, JPG, JPEG or PDF file.")
        data = item.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "Each file must be 10 MB or smaller.")
        uploads.append((filename, data))

    try:
        result = process_uploads(uploads)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except RuntimeError as error:
        raise HTTPException(502, "Document extraction service unavailable.") from error

    if isinstance(result, list):
        return PDFResult(total_pages=len(result), pages=result)
    return result
