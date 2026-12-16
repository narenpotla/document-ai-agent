"""Local synthetic PDF scheduling and XLSX generation checks. No network or DB."""
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from tempfile import SpooledTemporaryFile
from time import perf_counter, sleep
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from patient_export import write_workbook
from processor import process_uploads


def rows(n):
    for i in range(n):
        now = datetime.now(timezone.utc)
        yield SimpleNamespace(
            patient_number=f"PAT-{i:06d}", name=f"Example {i}", created_at=now,
            updated_at=now, sex="Other", age=31, date_of_birth=None, phone_number="001234567",
            id_number=f"EX{i}", address={"city": "Pune", "country": "India"}, patient_uuid=uuid4()
        )


if __name__ == "__main__":
    with pymupdf.open() as doc:
        for _ in range(3):
            doc.new_page().insert_text((30, 50), "Synthetic test page")
        uploads = [("test.pdf", doc.tobytes())]

    with patch("processor.extract_from_text", side_effect=lambda _: sleep(0.1)):
        for workers in (1, 2):
            start = perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(process_uploads, [uploads, uploads]))
            print(f"Two three-page PDFs, {workers} worker(s): {perf_counter()-start:.3f}s")

    for n in (1000, 20000):
        with SpooledTemporaryFile(max_size=2 * 1024 * 1024) as stream:
            start = perf_counter()
            write_workbook(rows(n), stream)
            print(f"{n} synthetic rows: {perf_counter()-start:.3f}s, {stream.tell()} bytes")
