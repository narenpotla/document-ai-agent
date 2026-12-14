
import os
import uuid


def save_result(data):

    os.makedirs("outputs", exist_ok=True)

    # Convert a single result into a list
    if not isinstance(data, list):
        data = [data]

    # Save each extracted result separately
    for index, item in enumerate(data):

        file_name = f"document_{uuid.uuid4().hex[:8]}_page_{index + 1}.json"

        file_path = os.path.join("outputs", file_name)

        with open(file_path, "w", encoding="utf-8") as file:
            file.write(item.model_dump_json(indent=4))

        print(f"Result saved to {file_path}")
