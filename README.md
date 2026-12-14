# Document Extraction AI

A command-line tool that extracts identity and address fields from JPG, JPEG, PNG, and PDF documents. It sends document images or extracted PDF text to an OpenRouter chat model, validates the returned JSON with Pydantic, and saves the result under `outputs/`.

## Requirements

- Python 3.10 or newer
- An OpenRouter API key with access to the configured model
- The packages in `requirements.txt`

## Setup

From the project root, create and activate a virtual environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file in the project root and add your API key:

```dotenv
OPENROUTER_API_KEY=your_openrouter_api_key
```

Keep `.env` private. Do not commit API keys or real identity documents.

## Run

Start the interactive command-line program from the project root:

```powershell
python src/main.py
```

Choose **Process a document**, enter its path, and the program prints the extracted JSON and saves a copy in `outputs/`. Choose **Exit** to quit. Relative paths are resolved from the current working directory.

Supported inputs are `.jpg`, `.jpeg`, `.png`, and `.pdf`. Files are limited to 10 MB, and PDFs are limited to 10 pages.

## Processing flow

1. `src/main.py` prompts for a path and reports validation or processing errors.
2. `src/processor.py` checks that the file exists, has a supported extension, and meets the size and page limits.
3. For images, `src/ai_engine.py` sends a base64 image to OpenRouter. For each PDF page, it sends selectable text when available; otherwise, it renders the page at 150 DPI and sends the resulting image.
4. `src/ai_engine.py` parses the model's JSON response and validates it as `ExtractedData`.
5. `src/output_handler.py` writes a uniquely named JSON file to `outputs/`.

## Output fields

Each extracted document or PDF page has this shape. Fields may be `null` when the source does not provide the information.

```json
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
```

`age` is an integer when present. `date_of_birth` is requested in `YYYY-MM-DD` form. A single image produces one object. A PDF produces an object with `total_pages` and a `pages` array, with one extraction result per page.

## Project layout

```text
src/
  main.py           Interactive command-line interface
  processor.py      Input validation and image/PDF routing
  ai_engine.py      OpenRouter requests and response validation
  schemas.py        Pydantic output models
  output_handler.py JSON file persistence
uploads/            Temporary rendered PDF pages and user-provided files
outputs/            Saved extraction results
```

The program expects to be launched from the project root because `.env`, `uploads/`, and `outputs/` use paths relative to the current working directory.

## Troubleshooting

- **`OPENROUTER_API_KEY not found`**: check that `.env` is in the project root and contains the variable with that exact name.
- **Unsupported format / size / page error**: use JPG, JPEG, PNG, or PDF; keep files at or below 10 MB and PDFs at or below 10 pages.
- **Invalid AI response**: the model did not return JSON that matches the extraction schema. Retry with a clearer, higher-quality source document.
- **API rate limit, timeout, or API error**: check OpenRouter access and retry later.

## Privacy and accuracy

Document images and extracted PDF text are sent to the configured OpenRouter model. Only process documents you are authorized to share with that service. The model may make mistakes; verify extracted values against the original document before relying on them.
