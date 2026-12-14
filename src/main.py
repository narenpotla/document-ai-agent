import os
from dotenv import load_dotenv
from openai import OpenAI

"""load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key
)

response = client.chat.completions.create(
    model="nvidia/nemotron-3.5-super-vl:free",
    messages=[
        {
            "role": "user",
            "content": "Explain what document extraction means in two sentences."
        }
    ]
)

print(response.choices[0].message.content)

from schemas import ExtractedData

data = ExtractedData(
    name="Rahul Kumar",
    sex="Male",
    age=22,
    address={
        "full_address": "House 12, MG Road, Hyderabad, Telangana",
        "house_number": "12",
        "street": "MG Road",
        "area": None,
        "city": "Hyderabad",
        "district": "Hyderabad",
        "state": "Telangana",
        "country": "India",
        "pin_code": "500001"
    },
    id_number="XXXX1234"
)

print(data.model_dump_json(indent=4))

from processor import process_document

file_path = "uploads/sample.jpg"

try:
    result = process_document(file_path)
    print(result.model_dump_json(indent=4))

except FileNotFoundError as error:
    print(error)

except ValueError as error:
    print(error)

from processor import process_document
from output_handler import save_result

file_path = "uploads/sample.jpg"

try:
    result = process_document(file_path)

    print(result.model_dump_json(indent=4))

    save_result(result)

except FileNotFoundError as error:
    print(error)

except ValueError as error:
    print(error)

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