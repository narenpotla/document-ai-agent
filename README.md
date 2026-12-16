# Happy Hospitals reception portal

Register patients, search records, correct details and download filtered Excel files. React calls FastAPI through a same-origin proxy. PostgreSQL stores verified registration details. Document extraction is optional.

**Start here**

[Deployment and rollback](DEPLOYMENT.md) · [Performance and security review](CODE_REVIEW.md) · [Frontend notes](frontend/README.md)

## Reception workflow

1. Search by name, phone, document ID, patient number or UUID before registering. The directory shows 30 matches per page. Use **Filters** for registration date, city, sex and age. Dates include both endpoints in India Standard Time.
2. Select **New patient** when viewing an existing record. Enter details manually or choose files if external AI is enabled. One to three images produce one patient draft. One PDF produces a draft per page. Select the intended page.
3. Verify all fields. Only the name is mandatory. A provided document ID is unique after removing whitespace and converting to uppercase. The app cannot reliably detect duplicates without an ID. Confirm that the ID belongs to the patient.
4. Select **Register patient** to save. The server generates a UUID and a display number. DOB determines completed years. In non-leap years, February 29 birthdays advance on March 1. Without DOB, a manually reported age stays fixed.
5. Open a result to edit. If another user has saved a change, reopen the record and review it before retrying. **Export Excel** includes every matching page, with identifiers and contact details. A blank search exports the full directory. Store downloaded files only in approved locations.

## Local development on Windows

Use synthetic data. Development mode is unauthenticated. Never publish Vite or the development API. Use Python 3.11, Node 24 and PostgreSQL 16. Use a new virtual environment instead of copying a checked-in environment.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -c constraints.txt -r requirements.txt
```

For the existing project database on port 5433, check its status with `python scripts/local_db.py status`. If it is stopped, run `python scripts/local_db.py start`. To create a **new** development cluster with the standard Windows PostgreSQL 16 installation, run `python scripts/local_db.py setup` once. It creates a separate cluster at `%USERPROFILE%\.document-ai\postgres16`. Protect its admin password file and the root `.env`. Do not use this setup script on a deployment host.

Alternatively, set `DATABASE_URL` in the root `.env` using the SQLAlchemy `postgresql+psycopg://` scheme. This takes precedence over `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD`. The optional `OPENROUTER_API_KEY` enables real calls in development. Missing credentials do not block manual registration.

Run these commands in the activated environment. The first two commands initialize the schema and indexes with the database owner.

```powershell
python src/patients.py
python scripts/indexes.py
python -m uvicorn api:app --app-dir src --host 127.0.0.1 --no-access-log
```

In another terminal, start the UI.

```powershell
cd frontend
npm ci
npm run dev
```

Open [the portal](http://localhost:5173) or [local API docs](http://127.0.0.1:8000/docs). Restart the API after configuration or Python changes. The Vite proxy strips the leading `/api` from requests.

## API contract

| Backend path | Behavior |
| --- | --- |
| GET /health | Process liveness |
| GET /health/db | Runs SELECT 1 and reports 200 or 503 |
| GET /capabilities | Whether the current staff member can export or use the extraction service |
| POST /extract | Repeat multipart field `file` for each image. Returns a draft or a PDF object with `total_pages` and `pages` |
| POST /patients | Creates a record and returns HTTP 201 |
| GET /patients | Lists matching summaries with total count in `X-Total-Count` |
| GET /patients/export | Uses the same search filters across all pages and returns an XLSX download |
| GET /patients/{id} | Fetches a complete record by integer database ID |
| PUT /patients/{id} | Replaces editable fields. Supply the record's original `updated_at` as `X-Record-Version` |

Example search: `/patients?city=Pune&min_age=18&registered_from=2026-01-01&registered_to=2026-01-31&page=1`. Filters combine with AND. The backend retains additional filter fields in the local API docs. Search terms can be sensitive, so keep query strings out of logs.

Example registration payload

```json
{
  "name": "Example Patient",
  "sex": null,
  "date_of_birth": "1995-06-15",
  "age": null,
  "phone_number": null,
  "id_number": null,
  "address": {
    "full_address": null, "house_number": null, "street": null,
    "area": null, "city": "Pune", "district": null,
    "state": null, "country": null, "pin_code": null
  }
}
```

## Extraction and local files

Select JPEG or PNG still images up to 16 megapixels, or one PDF up to 10 pages. Each file must fit within 10 MiB. Text pages use selectable text. Pages without text render at 150 DPI. The processor limits text to 30,000 characters per page and rendered images to 10 MiB per page and 30 MiB combined. Check scanned content on mixed pages manually. A model-reported patient mismatch returns 422. Detection is best effort.

The web API sends image content or PDF text to OpenRouter when requested. It does not save an original upload in the patient table. Temporary upload and export files may exist during processing. The standalone `python src/main.py` command requires Tkinter and **does** print and save extracted JSON in `outputs/`. It is separate from the portal and its access controls.

## Verification

```powershell
python -m unittest discover -s tests -v
python scripts/benchmark.py
cd frontend
npm run lint
npm run build
npm audit
```

The tests use a temporary in-memory patient database and simulated AI responses. The benchmark requires an initialized PostgreSQL development database and creates 20,000 synthetic rows in a session-local temporary table. Run it off the production host.

For common errors, see [operations and recovery](DEPLOYMENT.md).
