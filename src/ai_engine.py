
"""OpenRouter integration for extracting structured data from documents.

Image inputs are sent as base64 data URLs; text extracted from PDF pages is
sent as text. Responses are parsed as JSON and validated with
``schemas.ExtractedData`` before they leave this module.
"""

import os
import base64
import json

from dotenv import load_dotenv
from openai import (
    OpenAI,
    APIError,
    RateLimitError,
    APITimeoutError
)

from schemas import ExtractedData


# Load API key from .env
load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise ValueError("OPENROUTER_API_KEY not found in .env file")


# Connect to OpenRouter
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key
)


MODEL = "nvidia/nemotron-3.5-super-vl:free"


# Convert AI response into validated data
def parse_ai_response(response_text):
    """Parse model output JSON and validate it against ``ExtractedData``.

    Markdown code fences around the JSON are tolerated. Raises ``ValueError``
    when the response is malformed or does not satisfy the data schema.
    """

    try:
        response_text = response_text.strip()

        # Remove Markdown code fences if present
        if response_text.startswith("```"):
            response_text = response_text.split("\n", 1)[1]
            response_text = response_text.rsplit("```", 1)[0]

        data = json.loads(response_text)

        return ExtractedData.model_validate(data)

    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError(f"Invalid AI response: {error}")


# Handle API errors
def make_ai_request(messages):
    """Send chat messages to the configured OpenRouter model.

    Converts common OpenAI client failures into readable ``RuntimeError``
    messages for the command-line interface.
    """

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            timeout=60
        )

        return response.choices[0].message.content

    except RateLimitError:
        raise RuntimeError(
            "API rate limit reached. Try again later."
        )

    except APITimeoutError:
        raise RuntimeError(
            "AI request timed out. Try again."
        )

    except APIError as error:
        raise RuntimeError(
            f"AI API error: {error}"
        )


# Extract information from an image
def extract_document(image_path):
    """Extract identity and address data from an image file path."""

    with open(image_path, "rb") as image_file:
        image_data = base64.b64encode(
            image_file.read()
        ).decode("utf-8")

    messages = [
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
    "date_of_birth": null,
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
- Date of birth must be in YYYY-MM-DD format.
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

    result = make_ai_request(messages)

    return parse_ai_response(result)


# Extract information from text-based PDFs
def extract_from_text(document_text):
    """Extract identity and address data from selectable document text."""

    messages = [
        {
            "role": "user",
            "content": f"""
Extract information from this document.

Return JSON using exactly this structure:

{{
    "name": null,
    "sex": null,
    "age": null,
    "date_of_birth": null,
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
}}

Rules:
- Age must be an integer.
- Date of birth must be in YYYY-MM-DD format.
- Use null for missing information.
- Do not guess or infer missing information.
- Return only valid JSON.

Document:
{document_text}
"""
        }
    ]

    result = make_ai_request(messages)

    return parse_ai_response(result)
