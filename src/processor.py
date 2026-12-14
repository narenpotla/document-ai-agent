import os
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