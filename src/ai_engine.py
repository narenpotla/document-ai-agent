import os
import base64
from unittest import result
from dotenv import load_dotenv
from openai import OpenAI
from schemas import ExtractedData
import json

load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY")
)

def extract_document(image_path):

    with open(image_path, "rb") as image_file:
        image_data = base64.b64encode(image_file.read()).decode("utf-8")

    response = client.chat.completions.create(
        model="nvidia/nemotron-3.5-super-vl:free",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": """
Extract information using exactly this JSON structure:

{
    "name": null,
    "sex": null,
    "age": null,
    "address": {
        "full_address": null,
        "house_number": null,
        "street": null,
        "area": null,
        "city": null,
        "district": null,
        "state": null,
        "country": null,
        "pin_code": null
    },
    "id_number": null
}

Rules:
- Age must be an integer, not text.
- Use exactly these field names.
- Use null when information is unavailable.
- Do not guess or infer missing information.
- Return only valid JSON.
"""
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_data}"
                        }
                    }
                ]
            }
        ]
    )

    result = response.choices[0].message.content

    data = ExtractedData.model_validate(json.loads(result))

    return data
if __name__ == "__main__":
    result = extract_document("uploads/sample.jpg")
    print(result.model_dump_json(indent=4))