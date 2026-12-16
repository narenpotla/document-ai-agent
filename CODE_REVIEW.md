# Release review · Happy Hospitals

**15 December 2026 · Decision: suitable for controlled staging.** A local HTTPS deployment was exercised with generated credentials and a separate disposable PostgreSQL 16 cluster. This is a source review, dependency advisory check, targeted benchmark and functional acceptance run. It is not an independent penetration test, compliance assessment or capacity certification. Do not admit real patient records until the go-live checks below have owners and evidence.

## What changed and why

| Priority | Finding at review | Release change | Remaining work |
| --- | --- | --- | --- |
| Critical | The development API accepted patient reads, edits, extraction and workbook downloads without staff authentication. | Production nginx requires named logins over TLS. It overwrites the staff header, removes Authorization and cookies, and calls Uvicorn on an unexposed Unix socket. The API independently requires portal requests and explicitly grants bulk export. | Limit host and socket access. Do not run the dev server alongside a live deployment. Basic auth has no app logout, MFA or per-record permissions. See the runbook for shared terminals. |
| Critical | The Git index contained eight uploads and 7,312 files under venv. A full repository copy risks distributing private inputs and platform binaries. | Positive file selection for the source ZIP and images. Added ignore rules for new local files, secrets and exports. | Tracked originals and history remain. A repository owner must assess prior sharing and remove sensitive history where required. Rotate any previously disclosed passwords before reuse. |
| High | Complete images or extracted text could leave the hospital through OpenRouter. Mixed or ambiguous AI output can misidentify a patient. | Production AI is off by default. The API enforces this before parsing the body. The UI hides unavailable actions. Provider errors are sanitized, outputs bounded, and extraction remains separate from registration. | Obtain approval for the exact provider, retention terms and model. Verify field accuracy with representative synthetic fixtures. The prompt and mismatch flag cannot guarantee identity. |
| High | Header-only image checks and unrestricted PDF page rendering exposed memory and CPU to input dimensions. The file size check came after multipart parsing. | Gateway request cap and buffering, still image decoder checks, render pixel budget, per-page text limits, cumulative rendered bytes, bounded request concurrency and container limits. | Native parsers remain in-process. A highly compressed or complex PDF can still use significant resources before the output limit. For untrusted public intake use isolated, time-limited workers and a scanning policy. |
| High | Two receptionists could overwrite each other's edits. | The browser submits the original timestamp. Production requires it, and the API locks and compares before updating. Missing versions return 428, stale versions 409. | Direct development clients may omit the header. Concurrent writes and outage recovery should be exercised under realistic load. |
| High | Identifiers could enter access logs, provider exception text and validation responses. Exports contain complete contact details. | Disabled deployment access logs, sanitized API errors, no-store responses, server-side export permission and a minimal staff event log without query values. Export treats URLs and formulas as literal strings. | Query parameters can still appear in browser tools, upstream proxies and database telemetry. The event log does not identify a specific record or keep before/after values. Protect records, backups, downloaded files and operational logs. |
| Medium | Native PDF lock was held during all model requests, blocking other PDFs. Automatic retries could amplify delays. | Rendering and text preparation under the lock. Provider requests run after release. Two extraction jobs per worker, no automatic retries, 30 s SDK timeout and 1,500 response tokens per page. | Up to 10 serial calls per PDF. A socket timeout is not a hard wall-clock deadline. A failing page can still fail the full batch. |
| Medium | Searches ran two database queries with broad substring predicates and unnecessarily loaded full address and ID data. | PostgreSQL trigram indexes for name, phone and ID, registration date and city indexes, reduced directory projection, pool and statement timeouts. | Exact totals still require counting. Short patterns and deep offsets may scan many rows. Consider cursor pagination or optional totals after measuring actual growth. |
| Medium | The database cursor batched rows but Excel accumulated complete ZIP output in RAM. | Spill final output after 2 MiB, stream 64 KiB chunks, release the database connection before download, one workbook generation per worker. | The browser still collects the download as a Blob. Large exports use temporary space and hold a DB connection during generation. Use an audited asynchronous export job if routine exports approach server or browser limits. |
| Medium | Environment-specific dependencies and manual startup made releases difficult to repeat. | Tested Python constraints, npm lockfile, isolated Compose services, config template, setup scripts, smoke checks and rollback instructions. | Constraints are version pins, not hashes. Scan OS layers and refresh the image digests and advisory data on every deployment. |

## Measured performance

Directory workload on local PostgreSQL 16 using the project Python 3.11 environment. The script shadowed the patient table with 20,000 synthetic rows in a temporary table and rolled back. Each sample measures exact count, first page, ORM mapping and Pydantic summary validation. Two warmups then 20 measured calls per case. P95 is the 19th sorted value. Times exclude HTTP, rendering, connection setup and user typing debounce.

| Query | Matches | Before median / p95 (ms) | After bulk load median / p95 (ms) | Settled median / p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Recent | 20,000 | 5.72 / 6.71 | 3.53 / 4.61 | 2.97 / 3.83 |
| Name substring | 79 | 41.26 / 51.74 | 26.18 / 35.25 | 2.19 / 3.04 |
| Phone substring | 10 | 50.51 / 54.90 | 43.77 / 45.83 | 3.13 / 4.06 |
| City and sex | 67 | 27.85 / 30.20 | 2.62 / 3.47 | 2.32 / 3.54 |
| Registration day | 55 | 6.81 / 8.34 | 2.47 / 3.14 | 2.49 / 2.90 |

The first run had the original indexes and projection. The second used the revised projection and indexes immediately after inserting fixtures. The last run rebuilt **only temporary indexes** and analyzed the table. This is an intentionally favorable index state. It illustrates the difference after bulk loading, not a guaranteed improvement in production. No patient rows in the existing local database were modified. Run `python scripts/benchmark.py` on a development copy to reproduce the settled case. Avoid routine live reindexing on the strength of this sample alone.

### Other workloads

- Two synthetic three-page PDFs with a fixed 100 ms simulated provider delay per page took 0.620 s sequentially and 0.306 s with two workers. A regression test verifies the native lock is free during the provider call. These are scheduling measurements, not live AI latency.
- XLSX generation took 0.172 s for 1,000 generated rows (82,464 bytes) and 2.786 s for 20,000 rows (1,536,116 bytes). The latter is smaller than the spill threshold. This run did not test disk exhaustion, peak memory or client download speed. Run `python scripts/benchmark_io.py`.
- The production frontend build reported 300.38 kB JavaScript (97.91 kB gzip) and 10.75 kB CSS (2.63 kB gzip). The directory debounces text by 250 ms and cancels superseded requests. Browser cancellation does not necessarily stop an already running database query.
- The desktop utility and Windows local-cluster helper are development tools. The CLI prints identifiers to the terminal and writes JSON to disk. The helper writes two local credentials, one to the project environment file and an administrator password in the local cluster directory. Neither belongs in production.

## Evidence and coverage

| Check | Result |
| --- | --- |
| Backend tests | 24 passed. Includes date boundaries, UUID stability, conflicts, multiple images, PDF routing and limits, export across pages, literal spreadsheet values, validation privacy and middleware permissions. |
| Frontend | TypeScript, Vite production build and oxlint passed. |
| Package review | pip check passed. pip-audit reported no known advisories for 40 pinned application packages. npm audit reported zero known advisories across 151 dependency entries. Advisory coverage is time-dependent and does not cover the OS or trusted compute boundary. |
| Containers | Built both Linux targets. The API started as a non-root user with a read-only root. nginx configuration validation passed after fixing a Windows BOM. |
| HTTPS staging | Local certificate and throwaway logins. Unauthenticated request returned 401. Verified database health, creation, lookup, search, editing, required version, stale conflict, denied AI and XLSX response. Chrome confirmed a normal staff account could read records but could not export (403), and an authorized account could export (200). |
| Scope limits | Staging used a disposable database owner and test certificates. Real DNS, certificate renewal, production role grants, identity lifecycle, live AI, off-site restore, multi-hour load, resource exhaustion and third-party penetration testing were not verified. |

## Go-live checks

- **Operations** supplies trusted TLS, restricted routing, protected secrets, a least-privilege database account, validated backups and a timed restore. Verify outages, certificate renewal, login removal, monitoring and rollback.
- **Hospital data owner** approves who can read, edit and export, retention of identity numbers, workstation session handling and staff activity logging. Keep AI disabled until separately approved.
- **Engineering** runs representative concurrent traffic and worst-case allowed documents, tests stale writes, validates actual query plans, rechecks advisories and container images, and sets alert thresholds from observed workload.
- **Repository owner** reviews tracked uploads and Git history before any external distribution. Use only the release allowlist as a packaging boundary.

Review references include the [OWASP REST security guidance](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html), [PostgreSQL trigram index documentation](https://www.postgresql.org/docs/16/pgtrgm.html) and [PyMuPDF multiprocessing guidance](https://pymupdf.readthedocs.io/en/latest/recipes-multiprocessing.html).
