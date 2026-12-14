
"""Interactive command-line entry point for document extraction.

Run from the project root with ``python src/main.py``. The program prompts
for one document at a time and saves successful results under ``outputs/``.
"""

from processor import process_document
from output_handler import save_result


while True:

    print("\n===== DOCUMENT EXTRACTION AI =====")
    print("1. Process a document")
    print("2. Exit")

    choice = input("\nEnter your choice: ")

    if choice == "1":

        file_path = input("Enter document path: ")

        try:
            result = process_document(file_path)

            if isinstance(result, list):

                for index, item in enumerate(result):
                    print(f"\nPage {index + 1}:")
                    print(item.model_dump_json(indent=4))

            else:
                print("\nExtracted Information:")
                print(result.model_dump_json(indent=4))

            save_result(result)

        except FileNotFoundError as error:
            print(error)

        except ValueError as error:
            print(error)

        except Exception as error:
            print(f"Processing failed: {error}")

    elif choice == "2":
        print("Exiting application...")
        break

    else:
        print("Invalid choice. Try again.")
