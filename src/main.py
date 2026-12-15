"""Select a local document, print its extracted fields, and save the JSON."""

from output_handler import save_result
from processor import SUPPORTED_EXTENSIONS, process_document


def select_document():
    """Choose one patient's images or a PDF."""
    try:
        from tkinter import TclError, filedialog
    except ImportError as error:
        raise RuntimeError("The file picker requires Python with Tkinter installed.") from error

    patterns = tuple(f"*{ext}" for ext in SUPPORTED_EXTENSIONS)
    try:
        return filedialog.askopenfilenames(
            title="Select up to 3 images of one patient or 1 PDF",
            filetypes=[("Images and PDFs", patterns)],
        )
    except TclError as error:
        raise RuntimeError("Could not open the file picker. Check Tk and your desktop session.") from error


def main():
    while True:
        print("\n===== DOCUMENT EXTRACTION AI =====")
        print("1. Select 1-3 images (PNG, JPG, JPEG) or one PDF")
        print("2. Exit")
        choice = input("\nEnter your choice: ").strip()

        if choice == "2":
            return
        if choice != "1":
            print("Invalid choice. Try again.")
            continue

        try:
            file_path = select_document()
            if not file_path:
                continue

            print("Processing document...")
            result = process_document(file_path)
            if isinstance(result, list):
                for index, item in enumerate(result, start=1):
                    print(f"\nPage {index}:")
                    print(item.model_dump_json(indent=4))
            else:
                print("\nExtracted Information:")
                print(result.model_dump_json(indent=4))
            save_result(result)

        except (FileNotFoundError, ValueError, RuntimeError) as error:
            print(error)
        except Exception as error:
            print(f"Processing failed: {error}")


if __name__ == "__main__":
    main()
