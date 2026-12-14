
"""Validate input documents and route images or PDF pages for extraction."""

import os
import pymupdf

from ai_engine import extract_document, extract_from_text


# Validate the input file
def validate_file(file_path):
    """Check existence, supported extension, size, and PDF page count.

    Supported extensions are JPG, JPEG, PNG, and PDF. The maximum file size
    is 10 MiB and PDFs may contain at most 10 pages. Returns ``True`` if the
    checks pass; raises ``FileNotFoundError`` or ``ValueError`` otherwise.
    """

    if not os.path.exists(file_path):
        raise FileNotFoundError("File not found.")

    allowed_extensions = [".jpg", ".jpeg", ".png", ".pdf"]
    extension = os.path.splitext(file_path)[1].lower()

    if extension not in allowed_extensions:
        raise ValueError("Unsupported file format.")

    # Maximum file size: 10 MB
    max_size = 10 * 1024 * 1024

    if os.path.getsize(file_path) > max_size:
        raise ValueError("File exceeds 10 MB limit.")

    # Maximum PDF pages: 10
    if extension == ".pdf":

        document = pymupdf.open(file_path)

        if len(document) > 10:
            document.close()
            raise ValueError("PDF cannot contain more than 10 pages.")

        document.close()

    return True


# Process each page of a PDF individually
def process_pdf(file_path):
    """Extract one ``ExtractedData`` result for each page of a PDF.

    Pages with selectable text use text extraction. Pages without text are
    rendered to temporary PNG files and handled by the image extraction path.
    """

    document = pymupdf.open(file_path)
    results = []

    try:

        for page_number, page in enumerate(document):

            text = page.get_text().strip()

            # If selectable text exists, extract from text
            if text:

                result = extract_from_text(text)

            # Otherwise, treat the page as a scanned image
            else:

                pix = page.get_pixmap(dpi=150)

                image_path = (
                    f"uploads/temp_page_{page_number + 1}.png"
                )

                try:

                    pix.save(image_path)
                    result = extract_document(image_path)

                finally:

                    if os.path.exists(image_path):
                        os.remove(image_path)

            results.append(result)

    finally:

        document.close()

    return results


# Main document processing function
def process_document(file_path):
    """Validate and process a supported image or PDF.

    Returns one ``ExtractedData`` object for images, or a list of those
    objects (one per page) for PDFs.
    """

    validate_file(file_path)

    extension = os.path.splitext(file_path)[1].lower()

    # Process PDF documents
    if extension == ".pdf":

        return process_pdf(file_path)

    # Process JPG, JPEG and PNG images
    return extract_document(file_path)
