import sys
import unittest
from datetime import datetime
from io import BytesIO
from uuid import UUID
from xml.etree import ElementTree
from zipfile import ZipFile
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from api import app
from database import get_db
from patients import Base, Patient


class PatientTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool,
                               connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        self.engine = engine
        Base.metadata.create_all(engine)

        def session():
            with Session(engine) as db:
                yield db

        app.dependency_overrides[get_db] = session
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.patient = dict(name="Example Person", phone_number="+91 00000 12345",
                            id_number="test 123", age=30, address={"city": "Pune"})

    def test_register_search_edit(self):
        response = self.client.post("/patients", json=self.patient)
        self.assertEqual(response.status_code, 201)
        record = response.json()
        uuid = record["patient_uuid"]
        self.assertEqual(UUID(uuid).version, 4)
        self.assertEqual(self.client.get("/patients", params={"search": uuid}).json()[0]["id"], record["id"])
        for term in ["example", "00012345", "test123", record["patient_number"]]:
            hits = self.client.get("/patients", params={"search": term}).json()
            self.assertEqual([hit["id"] for hit in hits], [record["id"]])
            self.assertNotIn("id_number", hits[0])
        url = f"/patients/{record['id']}"
        self.assertEqual(self.client.get(url).json()["address"]["city"], "Pune")
        updated = self.client.put(url, json={**self.patient, "name": "New Name"})
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["patient_uuid"], uuid)
        conflict = self.client.put(url, json=self.patient, headers={"X-Record-Version": "stale"})
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(self.client.get(url).json()["name"], "New Name")
        self.assertEqual(self.client.get("/patients?search=example").json(), [])

    def test_validation_and_duplicates(self):
        self.assertEqual(self.client.post("/patients", json={"name": " "}).status_code, 422)
        self.assertEqual(self.client.post("/patients", json=self.patient).status_code, 201)
        duplicate = dict(self.patient, id_number="TEST123")
        self.assertEqual(self.client.post("/patients", json=duplicate).status_code, 409)
        self.assertEqual(len(self.client.get("/patients").json()), 1)
        self.assertEqual(self.client.get("/patients/99").status_code, 404)

    def test_combination_and_local_date_boundaries(self):
        with Session(self.engine) as db:
            for stamp in ("2026-01-01 18:29:59", "2026-01-01 18:30:00",
                          "2026-01-02 18:29:59", "2026-01-02 18:30:00"):
                db.add(Patient(name="Example", created_at=datetime.fromisoformat(stamp),
                               address={"city": "Pune"}, sex="Female", reported_age=30, phone_digits=""))
            db.commit()
        params = dict(registered_from="2026-01-02", registered_to="2026-01-02",
                      min_age=30, max_age=30, city="pune", sex="female")
        result = self.client.get("/patients", params=params)
        self.assertEqual([p["id"] for p in result.json()], [3, 2])
        self.assertEqual(self.client.get("/patients", params=dict(params, sex="Male")).json(), [])
        self.assertEqual(self.client.get("/patients", params=dict(params, max_age=20)).status_code, 422)

    def test_excel_matches_all_pages_and_keeps_text_literal(self):
        with Session(self.engine) as db:
            for n in range(32):
                db.add(Patient(name="=1+1", phone_digits="001234567", phone_number="001234567",
                               address={"city": "Mumbai" if n == 0 else "Pune"}))
            db.commit()
        params = {"city": "Pune", "page": 2}
        result = self.client.get("/patients", params=params)
        self.assertEqual(result.headers["x-total-count"], "31")
        self.assertEqual(len(result.json()), 1)
        response = self.client.get("/patients/export", params=params)
        self.assertEqual(response.status_code, 200)
        with ZipFile(BytesIO(response.content)) as book:
            sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
            rows = sheet.findall(".//{*}row")
            self.assertEqual(len(rows), 32)
            self.assertEqual(len({row[-1].find(".//{*}t").text for row in rows[1:]}), 31)
            self.assertIsNone(sheet.find(".//{*}f"))
            self.assertEqual(rows[1][1].find(".//{*}t").text, "=1+1")
            self.assertEqual(sheet.find(".//{*}c[@r='G2']//{*}t").text, "001234567")
