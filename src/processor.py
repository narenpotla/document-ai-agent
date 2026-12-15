"""Validate documents and route each page to the appropriate extractor."""

from pathlib import Path
from threading import Lock

import pymupdf

from ai_engine import extract_from_text, extract_images

MAX_IMAGES = 3
MAX_BYTES = 10 * 1024 * 1024
SIGNATURES = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".pdf": b"%PDF-",
}
SUPPORTED_EXTENSIONS = tuple(SIGNATURES)
_pdf_lock = Lock()  # PyMuPDF must not run concurrently in multiple threads.


def process_pdf(data):
    results = []
    with _pdf_lock, pymupdf.open(stream=data, filetype="pdf") as document:
        if document.needs_pass or not len(document):
            raise ValueError("Provide a non-empty PDF without password protection.")
        if len(document) > 10:
            raise ValueError("PDF cannot contain more than 10 pages.")

        for page in document:
            text = page.get_text().strip()
            if text:
                results.append(extract_from_text(text))
            else:
                png = page.get_pixmap(dpi=150).tobytes("png")
                results.append(extract_images([(png, "image/png")]))
    return results


def process_document(file_paths):
    """Accept a single local path or a desktop picker selection."""
    paths = [file_paths] if isinstance(file_paths, (str, Path)) else file_paths
    validate_selection(paths)
    uploads = []
    for filename in paths:
        path = Path(filename)
        with path.open("rb") as file:
            uploads.append((path.name, file.read(MAX_BYTES + 1)))
    return process_uploads(uploads)


def validate_selection(names):
    if not 1 <= len(names) <= MAX_IMAGES:
        raise ValueError("Select one to three images or a single PDF.")
    if len(names) > 1 and any(Path(name).suffix.lower() == ".pdf" for name in names):
        raise ValueError("Upload a PDF separately from other files.")


def validate_file(filename, data):
    """Validate the filename and file header before sending any content."""
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file format. Select a PNG, JPG, JPEG, or PDF file.")
    if len(data) > MAX_BYTES:
        raise ValueError("File exceeds 10 MB limit.")
    if not data.startswith(SIGNATURES[extension]):
        raise ValueError("File is empty or its content does not match its extension.")

    return extension


def process_uploads(uploads):
    """Validate the entire selection before sending any images to OpenRouter."""
    validate_selection([name for name, _ in uploads])
    extensions = [validate_file(name, data) for name, data in uploads]
    if extensions[0] == ".pdf":
        try:
            return process_pdf(uploads[0][1])
        except pymupdf.FileDataError as error:
            raise ValueError("Cannot read this PDF.") from error
    return extract_images([
        (data, "image/png" if ext == ".png" else "image/jpeg")
        for (_, data), ext in zip(uploads, extensions)
    ])
