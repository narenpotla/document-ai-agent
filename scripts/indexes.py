"""Add PostgreSQL indexes without blocking normal reads and writes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from database import get_engine

INDEXES = {
    "patients_registered": "(created_at)",
    "patients_city": "(lower(trim(address ->> 'city')))",
    "patients_name_trgm": "USING gin (name gin_trgm_ops)",
    "patients_id_trgm": "USING gin (id_number gin_trgm_ops)",
    "patients_phone_trgm": "USING gin (phone_digits gin_trgm_ops)",
}


def install():
    with get_engine().connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.exec_driver_sql("SET statement_timeout = '30min'")
        conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        for name, expression in INDEXES.items():
            conn.exec_driver_sql(
                f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON public.patients {expression}"
            )
            valid = conn.exec_driver_sql(
                f"SELECT indisvalid FROM pg_index WHERE indexrelid='public.{name}'::regclass"
            ).scalar_one()
            if not valid:
                raise RuntimeError(f"Invalid index {name}. Ask the database owner to rebuild it.")
        conn.exec_driver_sql("ANALYZE public.patients")


if __name__ == "__main__":
    install()
