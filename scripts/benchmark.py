"""Time the real directory query with synthetic rows isolated in pg_temp."""
import sys
from datetime import date
from pathlib import Path
from statistics import median
from time import perf_counter

from fastapi import Response
from sqlalchemy import text
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from database import get_engine
from patients import Filters, Summary, search_patients

cases = {
    "recent": Filters(),
    "name": Filters(search="Alpha"),
    "phone": Filters(search="710001234"),
    "city": Filters(city="City42", sex="Female"),
    "day": Filters(registered_from=date(2025, 1, 5), registered_to=date(2025, 1, 5)),
}

with get_engine().connect() as conn:
    # No persistent objects or real patient data are modified.
    conn.execute(text("CREATE TEMP TABLE patients (LIKE public.patients INCLUDING INDEXES) ON COMMIT DROP"))
    conn.execute(text("""
        INSERT INTO pg_temp.patients (id, patient_uuid, name, sex, phone_digits, address, id_number, created_at, updated_at)
        SELECT n, gen_random_uuid(), CASE WHEN n % 251 = 0 THEN 'Alpha' ELSE 'Example' END || n,
          CASE WHEN n % 3 = 0 THEN 'Female' ELSE 'Male' END, '71' || lpad(n::text, 8, '0'),
          json_build_object('city','City' || (n % 100),'full_address',repeat('A',100)),
          'EX' || n, date '2025-01-01' + (n % 365), now()
        FROM generate_series(1,20000) n
    """))
    # Flush pending GIN entries after bulk loading, as for a settled directory.
    conn.execute(text("REINDEX TABLE pg_temp.patients"))
    conn.execute(text("ANALYZE pg_temp.patients"))
    assert conn.scalar(text("SELECT 'patients'::regclass = 'pg_temp.patients'::regclass"))
    with Session(conn) as session:
        for label, filters in cases.items():
            samples = []
            response = Response()
            for _ in range(22):
                start = perf_counter()
                rows = search_patients(response, filters, session)
                for row in rows:
                    Summary.model_validate(row)
                samples.append((perf_counter() - start) * 1000)
                session.expunge_all()
            timings = sorted(samples[2:])
            print(label, response.headers["X-Total-Count"], "median %.2f ms p95 %.2f ms" %
                  (median(timings), timings[18]))
    conn.rollback()
