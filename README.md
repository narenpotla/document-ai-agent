# Document Extraction AI

Extract identity and address fields from JPG, JPEG, PNG, and PDF documents through a REST API or a desktop file picker. Both use OpenRouter and validate the extracted JSON with Pydantic.

## Requirements

- Python 3.10 or newer. Only the desktop picker needs Tkinter and a desktop session.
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

## PostgreSQL connection

The API reads `DATABASE_URL` (using `postgresql+psycopg://`) or separate `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` settings from the environment or root `.env`. Restart FastAPI after changes. Document extraction works independently of database availability.

For a new Windows development installation with PostgreSQL 16 installed in Program Files, run `python scripts/local_db.py setup` once. This creates a local server at `127.0.0.1:5433`, database `hospital_db`, and role `hospital_app`. It appends generated app credentials to the ignored `.env`. Keep the database directory and administrator password file under `%USERPROFILE%\.document-ai\postgres16` private.

The development server runs separately from the default PostgreSQL service. After reboot, run `python scripts/local_db.py start`. Use `python scripts/local_db.py status` to check it or `python scripts/local_db.py stop` to shut it down. Setup does not create patient tables or save extracted records.

## Happy Hospitals reception portal

Use synthetic records for local development. This portal has no staff authentication. Uploaded documents go to OpenRouter. Registering saves the reviewed fields, including any ID number entered, in PostgreSQL. The portal does not store the original upload.

With PostgreSQL running and the Python environment active, initialize the table and run the backend from the project root.

```powershell
python src/patients.py
python -m uvicorn api:app --app-dir src --no-access-log
```

In another terminal, start the frontend.

```powershell
cd frontend
npm ci
npm run dev
```

Open [Happy Hospitals](http://localhost:5173). The Vite proxy forwards `/api` requests to FastAPI on port 8000. The production build needs the same proxy mapping. Type details manually or click **Choose files**. Select up to three images of the same patient together, or use **Add image** to add more. Click a filename to remove it. Click **Extract details** to send the selection to OpenRouter. PDFs must be uploaded individually. For a multi-page PDF, select the page to use. Review all fields before clicking **Register patient**. Only the name is required. A supplied ID number must be unique.

Each patient has a stable UUIDv4 and a readable number such as `PAT-000001`. Run `python src/patients.py` on existing PostgreSQL installations to add UUIDs without changing the existing keys or patient numbers.

The directory shows 30 matches per page. Search by name, phone, ID number, patient number or UUID. **Filters** combines the search text with all selected criteria. Date ranges include both endpoints in India Standard Time. City, district, state, PIN and country use exact matches ignoring case. Select a patient to edit their record, then use **Save changes**. Use **New patient** to return to registration.

**Export Excel** downloads all matching records across pages, including IDs, UUIDs, contact details and addresses. With no filters or search text it exports all patients. Treat downloads as sensitive. Keep request query strings out of access logs because searches may include personal information.

| Route | Purpose |
| --- | --- |
| `POST /patients` | Register and generate a patient number |
| `GET /patients?search=...` | Search or list recent registrations |
| `GET /patients/export` | Download an Excel workbook with the same filters, ignoring pagination |
| `GET /patients/{id}` | Read a complete record |
| `PUT /patients/{id}` | Replace the editable fields |

Both list and export accept the same query parameters. For example, `/patients?city=Pune&sex=Female&min_age=18&registered_from=2026-01-01&registered_to=2026-01-31` finds adult women registered in January with Pune as their city. The list returns the matching count in `X-Total-Count`. Use `page=2` to request the next 30 records.

## Run the REST API

From the project root with your virtual environment active, run

```powershell
python -m uvicorn api:app --app-dir src --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs), expand **POST /extract**, choose **Try it out**, select up to three images or one PDF and click **Execute**. This sends document content to OpenRouter. Use a synthetic test document for the first request.

| Method | Route | Result |
| --- | --- | --- |
| GET | `/` | Welcome message |
| GET | `/health` | Service status without calling OpenRouter |
| GET | `/health/db` | Runs `SELECT 1` and returns 200 when connected or 503 when unavailable |
| POST | `/extract` | One patient from 1–3 images or one PDF with per-page results. Repeat the multipart field `file` for each image. |

Example request from a second PowerShell terminal

```powershell
curl.exe -F "file=@C:\path\to\example.pdf" http://127.0.0.1:8000/extract
```

The API returns JSON directly and skips the CLI's output files. Individual files over 10 MiB return 413. Unsupported extensions return 415. Missing files, mismatched file headers and PDFs over 10 pages return 422. Extraction service failures return 502.

The development server runs locally without authentication. For a reception portal, call it from an authenticated backend, keep the OpenRouter key on the server and set a request size limit before multipart parsing. Check that sending the documents to OpenRouter is permitted before processing real records.

## Run the desktop picker

Start the interactive command-line program from the project root:

```powershell
python src/main.py
```

Enter **1** to open the file picker. Select one to three images of one patient or one PDF from any folder and click **Open** to start extraction. The program prints the extracted JSON and saves a copy in `outputs/`. Click **Cancel** to return to the menu without sending a document or creating an output file. Enter **2** to quit.

Supported inputs are `.jpg`, `.jpeg`, `.png`, and `.pdf`. Files are limited to 10 MB, and PDFs are limited to 10 pages.

## Processing flow

1. `src/main.py` opens a multi-file picker or `src/api.py` accepts a multipart upload.
2. `src/processor.py` checks the extension, file header, size and PDF page count.
3. For images, `src/ai_engine.py` sends a base64 image to OpenRouter. For each PDF page, it sends selectable text when available; otherwise, it renders the page at 150 DPI and sends the resulting image.
4. `src/ai_engine.py` parses the model's JSON response and validates it as `ExtractedData`.
5. FastAPI returns JSON to the caller. In desktop mode, `src/output_handler.py` saves the JSON under `outputs/`.

## Output fields

Each extracted document or PDF page has this shape. Fields may be `null` when the source does not provide the information.

```json
{
  "name": null,
  "sex": null,
  "age": null,
  "date_of_birth": null,
  "phone_number": null,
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

The app calculates `age` in completed years from `date_of_birth` (`YYYY-MM-DD`) using the computer's local date at extraction time. This overrides any printed age. For February 29 birthdays, age increases on March 1 in non-leap years. If the DOB is missing, invalid, or in the future, the app uses the printed age or `null`.

`phone_number` is a string that preserves the printed formatting, including country codes and leading zeros. It defaults to `null` when the person's number is missing or unclear.

An image selection produces one combined object. The model receives all images together and is instructed to leave conflicting values blank. A reported patient mismatch returns 422. Always verify that the images belong to the same person. A PDF produces an object with `total_pages` and a `pages` array, with one extraction result per page.

## Project layout

```text
src/
  api.py            FastAPI endpoints
  database.py       PostgreSQL connection pool and request sessions
  main.py           Interactive command-line interface
  processor.py      Input validation and image/PDF routing
  ai_engine.py      OpenRouter requests and response validation
  schemas.py        Pydantic output models
  output_handler.py JSON file persistence
uploads/            Sample and user-provided files
outputs/            Saved extraction results
```

Launch from the project root to keep saved JSON in the project's `outputs/` folder. Selected files stay in their original location.

## Tests

Install `httpx` for FastAPI's test client and run `python -m unittest discover -s tests -v` from the project root. The tests simulate OpenRouter responses.

## Troubleshooting

- If the picker won't open, run `python -m tkinter` from the same environment. A small test window should appear. On Windows, use the Python installer’s **Modify** option to enable **tcl/tk and IDLE** if needed.
- **`OPENROUTER_API_KEY not found`**: check that `.env` is in the project root and contains the variable with that exact name.
- **Unsupported format / size / page error**: use JPG, JPEG, PNG, or PDF; keep files at or below 10 MB and PDFs at or below 10 pages.
- **Invalid AI response**: the model did not return JSON that matches the extraction schema. Retry with a clearer, higher-quality source document.
- **API rate limit, timeout, or API error**: check OpenRouter access and retry later.

## Privacy and accuracy

Document images and extracted PDF text are sent to the configured OpenRouter model. Only process documents you are authorized to share with that service. The model may make mistakes; verify extracted values against the original document before relying on them.
