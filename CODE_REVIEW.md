# Code Review: Document Extraction AI

**Review scope:** `src/main.py`, `src/processor.py`, `src/ai_engine.py`, `src/schemas.py`, `src/output_handler.py`, and `requirements.txt`.

**Review type:** Static review of the current working tree. No code was changed and no tests or live API calls were run.

## Summary

The project has a straightforward, readable pipeline and already handles common API errors, closes PDF documents, and removes rendered temporary page images in a `finally` block. The main risks are at the boundaries: credentials are required during module import, some PDF pages can be silently only partially analyzed, AI response validation has gaps, and multiple PDF pages are sent as serial network requests. Image payload construction and page text have no independent resource limits beyond the original file-size and page-count caps.

The most valuable work to prioritize is:

1. Defer credential/client initialization until an extraction is requested, and make startup/configuration failures actionable.
2. Handle mixed text-and-image PDF pages and validate the actual model response shape and field constraints.
3. Reduce PDF latency and memory use while keeping predictable per-document resource limits.
4. Make temporary/output file handling safe under parallel runs and improve diagnostics.

## Findings

### High: Importing the processing module requires a configured API key

**Location:** `src/ai_engine.py:24-37`; imported by `src/processor.py:7` and then by `src/main.py:8`.

`OPENROUTER_API_KEY` is read and checked at module import time. If it is absent, importing `processor` raises `ValueError` before the CLI menu starts. This prevents even non-processing entry points and makes the module difficult to reuse in tooling, documentation generation, or tests that do not need the network. The message says the key is missing “in .env” even though the value may also be supplied by the process environment.

**Impact:** Poor startup behavior and tight coupling between importing code and external configuration.

**Recommendation:** Load and validate configuration when constructing the API client or beginning a request. Keep import side effects minimal, and report whether the expected environment variable is absent without implying a single configuration source.

### High: Text-bearing PDF pages may have their scanned content ignored

**Location:** `src/processor.py:63-82`.

The code treats any non-empty `page.get_text()` result as proof that the page is fully text-based. A common hybrid page contains selectable headings or a small text layer plus a scanned image of the actual ID. In that case only the text layer is sent to the model, so fields present in the image can be omitted without an error.

**Impact:** Silent extraction omissions on mixed-content PDFs; output may look valid while being incomplete.

**Recommendation:** Use a policy that accounts for both text and rendered page content. For example, render pages and use a documented text-vs-image decision threshold, or allow the image path when extracted text is sparse. Consider a configurable page-processing mode for cases where both channels matter.

### High: Model output can fail outside the handled error path or pass weak validation

**Location:** `src/ai_engine.py:44-64`, `src/ai_engine.py:75-82`; `src/schemas.py:7-27`.

- `message.content` can be `None`, and the response may have no choices. `.strip()` or `[0]` then raises `AttributeError` or `IndexError`; these cases are not converted to the documented invalid-response/API errors.
- A fenced response with no newline after the opening fence can cause `IndexError` at line 56.
- Pydantic validates `age` as an integer but does not constrain it to a sensible range. `date_of_birth` is only a string, so the requested `YYYY-MM-DD` format is not enforced.
- Pydantic's default handling generally ignores unrecognized fields. A response containing misspelled keys can therefore validate while silently losing those values.

**Impact:** Intermittent failures surface as generic processing errors, and structurally valid output may still contain invalid or silently discarded fields.

**Recommendation:** Check the response object and content before parsing; make fenced JSON parsing robust or avoid fences through a structured-output mode where supported. Add strict schema rules for dates, age, and extra keys, with error messages that identify the affected field.

### High: PDF page requests are serial, multiplying end-to-end latency

**Location:** `src/processor.py:61-90`; request timeout at `src/ai_engine.py:75-80`.

Each page is fully processed before the next request starts. A ten-page PDF therefore makes up to ten independent model round trips. If requests approach the configured 60-second timeout, request time alone can approach ten minutes, excluding rendering, retries, parsing, and saving. The interactive CLI blocks for the entire duration and provides no progress indication.

**Impact:** Long wait times for multi-page PDFs and poor feedback during slow or rate-limited API calls.

**Recommendation:** Add progress reporting first. Then consider bounded concurrency or a supported batch/multi-page request, while respecting provider limits and preserving page order. Define a document-level deadline and cancellation behavior. Avoid unbounded fan-out because it can worsen rate limiting.

### High: Image handling makes multiple full-size in-memory copies and mislabels PNGs

**Location:** `src/ai_engine.py:104-107`, `src/ai_engine.py:149`; PDF rendering at `src/processor.py:73-82`.

The image is read fully into memory, base64-encoded into a second representation (about one third larger), then embedded into the request payload. A 10 MiB input can therefore produce roughly 13.3 MiB of base64 alone, before Python string/object and HTTP serialization overhead. Rendered PDF pages also pass through a temporary disk file and then this same copy/encode path. In addition, every image is labeled `image/jpeg`, including PNG inputs and rendered PNG pages.

**Impact:** Higher peak memory and upload cost, especially on scanned pages; incorrect MIME metadata can cause provider-side decoding failures or inconsistent behavior.

**Recommendation:** Detect/normalize image formats and set the matching MIME type. Resize or recompress within a quality policy before upload, and use a provider-supported upload/file mechanism if available. Measure typical page dimensions and establish a pixel/dimension limit, since a compressed file-size cap alone does not bound decoded image memory.

### Medium: PDF text volume is not bounded independently of PDF file size

**Location:** `src/processor.py:63-68`; interpolation into the request at `src/ai_engine.py:165-201`.

The 10 MiB cap and 10-page cap do not place a clear bound on extracted text characters or model tokens. Dense or adversarial PDFs can generate large text strings, large prompts, slow requests, context-limit errors, or unexpected cost. The same large string is interpolated into a new prompt for each page request.

**Impact:** Unpredictable latency and provider failures for text-heavy PDFs, with avoidable data transfer.

**Recommendation:** Add a per-page text/token budget and an explicit strategy when it is exceeded (for example, selective text extraction or rendering). Record size/count metrics without recording document contents.

### Medium: Deterministic temporary filenames collide across concurrent runs

**Location:** `src/processor.py:75-87`.

Rendered pages use `uploads/temp_page_N.png`. Two simultaneous runs processing scanned PDFs can overwrite each other's page image; one run can also remove a file while the other is reading it. The path is relative to the working directory, and the function assumes `uploads/` exists.

**Impact:** Incorrect page contents, intermittent file errors, and avoidable failure when the expected directory is missing.

**Recommendation:** Use a unique temporary directory/file per processing operation and ensure cleanup is scoped to that operation. Prefer passing rendered image bytes directly where practical to avoid disk I/O.

### Medium: PDF validation opens the document twice and resource cleanup is not exception-safe in validation

**Location:** `src/processor.py:34-43`, `src/processor.py:56`.

`validate_file` opens the PDF to count pages, closes it, and `process_pdf` opens it again. This adds parsing/open overhead. Also, the close in validation is not protected by `finally`; if an exception occurs after opening and before the explicit close, the document handle can leak. The file can also change between validation and the second open.

**Impact:** Unnecessary work for PDFs and less reliable cleanup on malformed or changing files.

**Recommendation:** Open the PDF once in a context-managed processing path, validate its page count on that open handle, and ensure every exit closes it.

### Medium: Input checks use extension and size, but not file content or decode limits

**Location:** `src/processor.py:19-45`.

The extension is trusted as the format indicator. A renamed, corrupt, encrypted, or otherwise unsupported file reaches PyMuPDF or the model path. Image files are not decoded locally before upload, and no pixel dimensions are checked. Errors from these cases may bubble into the broad generic handler in the CLI.

**Impact:** Confusing errors and limited protection from highly compressed images that expand to large decoded surfaces.

**Recommendation:** Validate file signatures and decode the image/PDF before sending it externally. Set image dimension/pixel limits, handle encrypted PDFs explicitly, and translate known parse errors into user-actionable messages.

### Medium: Prompt content and document content share one instruction channel

**Location:** `src/ai_engine.py:165-201`; image extraction prompt at `src/ai_engine.py:115-143`.

For text PDFs, extracted document content is inserted directly after the extraction instructions in the same user message. A document can contain text that looks like instructions to the model. The prompt asks the model to extract and not infer, but does not clearly mark source text as untrusted data or tell it to ignore instructions found inside the document. Images can contain the same kind of adversarial text.

**Impact:** Model behavior can be diverted by document content, causing unreliable output or responses unrelated to the requested schema.

**Recommendation:** Clearly separate system/developer instructions from document data, delimit text as untrusted input, and validate output independently. Treat prompt guidance as a mitigation rather than a security boundary.

### Medium: Output names have a small collision space and writes are not atomic

**Location:** `src/output_handler.py:15-31`.

Only eight hex characters (32 random bits) are used in each filename. A collision is unlikely for a small personal workload but becomes more likely as the output directory accumulates files; opening with `"w"` silently replaces an existing result on collision. A process interruption during `json.dump` can also leave a truncated file.

**Impact:** Possible silent loss of an earlier extraction and partial output artifacts.

**Recommendation:** Use the full UUID or exclusive file creation and write to a temporary file followed by an atomic replace. Consider returning the saved path instead of only printing it, so callers can report/save it consistently.

### Medium: No application-level observability or retry guidance for transient failures

**Location:** `src/ai_engine.py:75-97`; `src/main.py:39-46`.

The request wrapper maps rate limiting, timeout, and API errors to `RuntimeError`, but provides no retry/backoff policy, request/page context, or structured log. The CLI catches all remaining exceptions and prints only their message. That is user-friendly in the short term but makes diagnosing provider response changes, malformed files, and implementation bugs difficult. The OpenAI SDK may also perform its own retries, so effective retry timing should be made explicit rather than assumed.

**Impact:** Slow failures can appear frozen, transient errors require manual reruns, and production diagnosis lacks context.

**Recommendation:** Add bounded exponential backoff for retryable conditions, clearly define retry count and overall timeout, report page progress, and log exception details to a diagnostic channel without logging document contents, API keys, or extracted PII.

### Low: CLI loop runs at import time and has limited input/error behavior

**Location:** `src/main.py:12-53`.

The menu starts whenever `main.py` is imported, and EOF or keyboard interruption at `input()` is not handled. This complicates reuse and can produce a traceback during normal terminal shutdown.

**Impact:** Reduced testability/reusability and rough shutdown behavior.

**Recommendation:** Move the loop into `main()` and call it under an `if __name__ == "__main__":` guard; handle `EOFError` and `KeyboardInterrupt` as normal exits.

### Low: Schema default and field types leave room for model/data drift

**Location:** `src/schemas.py:3-27`.

`address: Address = Address()` uses a constructed model instance as the default, and optional typing uses `Optional` rather than newer union syntax (a style choice, not a runtime defect). More substantively, IDs and postal codes correctly use strings, but the schema does not state constraints or forbid unexpected keys, and there is no confidence/source trace for ambiguous extracted values.

**Impact:** Weaker guarantees around data quality and limited ability to audit low-confidence fields.

**Recommendation:** Use a factory default for nested models, encode enforceable field constraints, and consider confidence/evidence metadata if downstream users need auditable extraction.

### Low: Configuration and model selection are hard-coded

**Location:** `src/ai_engine.py:34-40`.

The API base URL and model are fixed in code. Model availability, performance, limits, and cost can change independently of the application, and switching environments requires source edits.

**Impact:** Operational changes require code changes and redeployment; behavior is harder to tune per environment.

**Recommendation:** Make model, base URL, and timeout configurable with validated defaults. Pin and document dependency versions for reproducible installs.

## Bottleneck map

| Stage | Current cost driver | Likely symptom | Best first improvement |
| --- | --- | --- | --- |
| PDF opening | Opened once for validation and again for processing | Extra startup delay, especially on larger PDFs | Validate and process through one managed document handle |
| Page extraction | One serial remote model call per page | PDF time grows roughly with page count; little feedback | Progress reporting, then bounded parallelism or batching |
| Scanned page rendering | 150 DPI rasterization, PNG disk write, reread, base64 encode | CPU/disk delay and peak memory on large pages | Render to bytes and resize to a measured pixel budget |
| Image request construction | Full file read plus ~33% base64 expansion and JSON/HTTP copies | Memory spikes and larger uploads | Normalize/compress and enforce dimensions; avoid redundant copies |
| Text PDF requests | Full extracted text embedded without token cap | Context errors and unpredictable model latency | Per-page text/token budget and oversize handling |
| Model response parsing | Free-form text JSON parsing | Retries by user after fences, empty responses, or schema drift | Structured output where available plus defensive response checks |
| Output persistence | Pretty-print serialization and direct write | Small local cost; possible partial/overwritten files | Unique exclusive name and atomic write |

## Suggested implementation order

1. Fix startup configuration behavior and response parsing/validation gaps.
2. Correct mixed-content PDF handling and add bounds for page pixels and extracted text.
3. Make temporary files unique and output writes collision-safe.
4. Add page progress and explicit timeout/retry behavior; optimize serial request latency only after measuring provider limits.
5. Add structured diagnostics and then benchmark representative text PDFs, scanned PDFs, and image inputs.

## Verification limits

This review is based on source inspection only. It does not verify the currently configured OpenRouter model's availability, provider-specific image payload behavior, API retry defaults for the installed SDK version, or extraction quality on sample documents. Those require runtime checks and representative fixtures.
