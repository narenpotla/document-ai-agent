import os
import uuid

def save_result(data):

    os.makedirs("outputs", exist_ok=True)

    file_name = f"document_{uuid.uuid4().hex[:8]}.json"
    file_path = os.path.join("outputs", file_name)

    with open(file_path, "w", encoding="utf-8") as file:
        file.write(data.model_dump_json(indent=4))

    print(f"Result saved to {file_path}")