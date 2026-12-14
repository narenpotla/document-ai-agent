
"""Serialize extraction results as JSON files in the outputs directory."""

import os
import uuid


def save_result(data):
    """Save one result or a list of page results to a uniquely named file.

    PDF results are wrapped with ``total_pages`` and ``pages`` keys. The
    output directory is created if needed; the chosen path is printed.
    """

    os.makedirs("outputs", exist_ok=True)

    file_name = f"document_{uuid.uuid4().hex[:8]}.json"
    file_path = os.path.join("outputs", file_name)

    if isinstance(data, list):
        output_data = {
            "total_pages": len(data),
            "pages": [item.model_dump() for item in data]
        }
    else:
        output_data = data.model_dump()

    import json

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(output_data, file, indent=4, ensure_ascii=False)

    print(f"Result saved to {file_path}")
