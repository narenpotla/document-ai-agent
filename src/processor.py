"""Validate documents and route each page to the appropriate extractor."""

from io import BytesIO
from pathlib import Path
from threading import Lock

import pymupdf
from PIL import Image

from ai_engine import extract_from_text, extract_images

MAX_IMAGES = 3
MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 16_000_000
MAX_PAGE_TEXT = 30_000
SIGNATURES = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".pdf": b"%PDF-",
}
SUPPORTED_EXTENSIONS = tuple(SIGNATURES)
_pdf_lock = Lock()  # PyMuPDF must not run concurrently in multiple threads.


def prepare_pdf(data):
    """Serialize native rendering, never the remote requests."""
    pages = []
    total = 0
    with _pdf_lock, pymupdf.open(stream=data, filetype="pdf") as document:
        if document.needs_pass or not len(document):
            raise ValueError("Provide a non-empty PDF without password protection.")
        if len(document) > 10:
            raise ValueError("PDF cannot contain more than 10 pages.")

        for page in document:
            text = page.get_text().strip()
            if len(text) > MAX_PAGE_TEXT:
                raise ValueError("Too much text on a PDF page. Please split the document.")
            if text:
                pages.append(text)
            else:
                rect = (page.rect * pymupdf.Matrix(150 / 72, 150 / 72)).irect
                if rect.is_empty or rect.width * rect.height > MAX_PIXELS:
                    raise ValueError("PDF page is too large to render.")
                png = page.get_pixmap(dpi=150).tobytes("png")
                total += len(png)
                if len(png) > MAX_BYTES or total > 3 * MAX_BYTES:
                    raise ValueError("Rendered PDF is too large. Please split the document.")
                pages.append(png)
    return pages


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

    if extension != ".pdf":
        try:
            with Image.open(BytesIO(data), formats=["PNG" if extension == ".png" else "JPEG"]) as image:
                if image.width * image.height > MAX_PIXELS or getattr(image, "is_animated", False):
                    raise ValueError("Select a still image up to 16 megapixels.")
                image.load()
        except (OSError, SyntaxError, Image.DecompressionBombError) as error:
            raise ValueError("Cannot read this image.") from error

    return extension


def process_uploads(uploads):
    """Validate the entire selection before sending any images to OpenRouter."""
    validate_selection([name for name, _ in uploads])
    extensions = [validate_file(name, data) for name, data in uploads]
    if extensions[0] == ".pdf":
        try:
            pages = prepare_pdf(uploads[0][1])
        except pymupdf.FileDataError as error:
            raise ValueError("Cannot read this PDF.") from error
        return [
            extract_from_text(page) if isinstance(page, str) else extract_images([(page, "image/png")])
            for page in pages
        ]
    return extract_images([
        (data, "image/png" if ext == ".png" else "image/jpeg")
        for (_, data), ext in zip(uploads, extensions)
    ])
