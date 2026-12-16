import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from access import PortalAccess
from api import app
from processor import _pdf_lock, process_uploads
from schemas import ExtractedData


class ReleaseTests(unittest.TestCase):
    def test_gateway_requirements(self):
        # Standalone fixture exercises the production middleware independently.
        from fastapi import FastAPI, Request
        fixture = FastAPI()
        fixture.add_middleware(PortalAccess, production=True, exporters={"manager"})

        @fixture.get("/patients/export")
        def export(request: Request):
            return request.state.can_export

        with TestClient(fixture) as client:
            self.assertEqual(client.get("/patients/export").status_code, 401)
            client.headers["x-staff-user"] = "clerk"
            self.assertEqual(client.get("/patients/export").status_code, 403)
            client.headers["x-portal-request"] = "1"
            self.assertEqual(client.get("/patients/export").status_code, 403)
            self.assertEqual(client.post("/extract").status_code, 403)
            client.headers["x-staff-user"] = "manager"
            response = client.get("/patients/export")
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json())
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(client.get("/docs").status_code, 404)

    def test_validation_privacy_and_limits(self):
        with TestClient(app) as client:
            result = client.get("/patients", params={"registered_from": "sensitive-input"})
            self.assertEqual(result.status_code, 422)
            self.assertNotIn("sensitive-input", result.text)
            self.assertEqual(client.post("/patients", content=b"x" * 65537).status_code, 413)
            self.assertEqual(client.get("/health", headers={"origin": "https://example.org"}).status_code, 403)

    @patch("processor.extract_images")
    def test_image_decoder_and_page_size(self, extract):
        with self.assertRaises(ValueError):
            process_uploads([("x.jpg", bytes.fromhex("ffd8ff"))])
        with pymupdf.open() as pdf:
            pdf.new_page(width=3000, height=3000)
            with self.assertRaises(ValueError):
                process_uploads([("x.pdf", pdf.tobytes())])
        extract.assert_not_called()

    def test_pdf_lock_does_not_cover_provider(self):
        def fake_request(text):
            self.assertFalse(_pdf_lock.locked())
            return ExtractedData()

        with pymupdf.open() as pdf, patch("processor.extract_from_text", side_effect=fake_request):
            pdf.new_page().insert_text((20, 50), "Synthetic fixture")
            self.assertEqual(len(process_uploads([("x.pdf", pdf.tobytes())])), 1)
