import os
import pymupdf
from ai_engine import extract_document

def validate_file(file_path):

    if not os.path.exists(file_path):
        raise FileNotFoundError("File not found.")

    allowed_extensions = [".jpg", ".jpeg", ".png", ".pdf"]

    extension = os.path.splitext(file_path)[1].lower()

    if extension not in allowed_extensions:
        raise ValueError("Unsupported file format.")

    return True

def process_document(file_path):

    validate_file(file_path)

    result = extract_document(file_path)

    return result

def extract_pdf_text(file_path):

    document = pymupdf.open(file_path)

    pages = []

    for page in document:
        text = page.get_text()
        pages.append(text)

    document.close()

    return "\n".join(pages)
def convert_pdf_to_images(file_path):

    document = pymupdf.open(file_path)

    image_paths = []

    for page_number, page in enumerate(document):

        pix = page.get_pixmap(dpi=150)

        image_path = f"uploads/page_{page_number + 1}.png"

        pix.save(image_path)

        image_paths.append(image_path)

    document.close()

    return image_paths

def extract_scanned_pdf(file_path):

    image_paths = convert_pdf_to_images(file_path)

    results = []

    for image_path in image_paths:
        result = extract_document(image_path)
        results.append(result)

    return results
def process_document(file_path):

    validate_file(file_path)

    extension = os.path.splitext(file_path)[1].lower()

    if extension == ".pdf":
        result = extract_scanned_pdf(file_path)
    else:
        result = extract_document(file_path)

    return result
if __name__ == "__main__":
    text = extract_pdf_text("uploads/sample_scanned_pdf.pdf")
    print(text)