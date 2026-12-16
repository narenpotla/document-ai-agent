import base64
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from api import app
from schemas import ExtractedData


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        mock = patch("ai_engine.get_client")
        self.provider = mock.start()
        self.addCleanup(mock.stop)
        self.create = self.provider.return_value.chat.completions.create
        self.create.return_value.choices[0].message.content = '{"date_of_birth":"2000-01-01"}'

    def upload(self, name, data):
        return self.client.post("/extract", files={"file": (name, data)})

    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["status"], "healthy")
        self.provider.assert_not_called()

    @patch("api.get_engine")
    def test_database_probe(self, engine):
        response = self.client.get("/health/db")
        self.assertEqual(response.json(), {"status": "connected"})
        connection = engine.return_value.connect.return_value.__enter__.return_value
        self.assertEqual(str(connection.execute.call_args.args[0]), "SELECT 1")

    @patch("api.get_engine", side_effect=RuntimeError("private configuration"))
    def test_database_unavailable(self, engine):
        response = self.client.get("/health/db")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_images(self):
        with pymupdf.open() as pdf:
            pixmap = pdf.new_page(width=50, height=50).get_pixmap()
        for ext in ["PNG", "jpg", "jpeg"]:
            with self.subTest(ext=ext):
                data = pixmap.tobytes("png" if ext == "PNG" else "jpeg")
                response = self.upload("photo ID." + ext, data)
                self.assertEqual(response.status_code, 200)
                expected = ExtractedData(date_of_birth="2000-01-01").model_dump()
                self.assertEqual(response.json(), expected)
                self.assertEqual(response.json()["age"], date.today().year - 2000)
                self.assertIsNone(response.json()["phone_number"])

    def test_images_share_one_model_request(self):
        with pymupdf.open() as pdf:
            pix = pdf.new_page(width=40, height=40).get_pixmap()
            images = [('front.png', pix.tobytes('png')), ('back.JPG', pix.tobytes('jpeg')),
                      ('contact.jpeg', pix.tobytes('jpeg'))]
        self.create.return_value.choices[0].message.content = (
            '{"name":"Example","address":{"city":"Pune"},"phone_number":null}'
        )
        for count in (2, 3):
            self.create.reset_mock()
            files = [('file', item) for item in images[:count]]
            response = self.client.post('/extract', files=files)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['name'], 'Example')
            self.assertEqual(response.json()['address']['city'], 'Pune')
            self.assertIsNone(response.json()['phone_number'])
            self.create.assert_called_once()
            content = self.create.call_args.kwargs['messages'][-1]['content']
            self.assertEqual(len(content), count + 1)
            for i, part in enumerate(content[1:]):
                prefix, data = part['image_url']['url'].split(',')
                self.assertEqual(prefix, 'data:image/jpeg;base64' if i else 'data:image/png;base64')
                self.assertEqual(base64.b64decode(data), images[i][1])

    def test_batch_validation_and_mismatch(self):
        with pymupdf.open() as pdf:
            image = ('file', ('front.jpg', pdf.new_page(width=20, height=20).get_pixmap().tobytes("jpeg")))
        for batch in ([image] * 4, [image, ('file', ('back.png', b'wrong'))],
                      [image, ('file', ('x.pdf', b'%PDF-'))]):
            self.assertEqual(self.client.post('/extract', files=batch).status_code, 422)
        self.provider.assert_not_called()
        self.create.return_value.choices[0].message.content = '{"different_patients":true}'
        response = self.client.post('/extract', files=[image, image])
        self.assertEqual(response.status_code, 422)
        self.assertIn('different patients', response.json()['detail'])

    def test_pdf(self):
        self.create.return_value.choices[0].message.content = '{"phone_number":"+44 (0)20 7946 0100"}'
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=100, height=100)
            page.insert_text((10, 30), "Example")
            png = page.get_pixmap().tobytes("png")
            scan = pdf.new_page(width=100, height=100)
            scan.insert_image(scan.rect, stream=png)
            data = pdf.tobytes()
        response = self.upload("test.pdf", data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_pages"], 2)
        self.assertEqual(len(response.json()["pages"]), 2)
        for page in response.json()["pages"]:
            self.assertEqual(page["phone_number"], "+44 (0)20 7946 0100")
        first, second = self.create.call_args_list
        self.assertIn("Example", first.kwargs["messages"][-1]["content"])
        self.assertEqual(second.kwargs["messages"][-1]["content"][1]["type"], "image_url")

    def test_invalid_uploads(self):
        with pymupdf.open() as pdf:
            for _ in range(11):
                pdf.new_page()
            self.assertEqual(self.upload("long.pdf", pdf.tobytes()).status_code, 422)
        self.assertEqual(self.client.post("/extract").status_code, 422)
        self.assertEqual(self.upload("x.txt", b"text").status_code, 415)
        self.assertEqual(self.upload("x.jpg", b"text").status_code, 422)
        self.assertEqual(self.upload("empty.png", b"").status_code, 422)
        with patch("api.MAX_BYTES", 10):
            self.assertEqual(self.upload("big.png", bytes(11)).status_code, 413)
        self.provider.assert_not_called()

    def test_provider_failure_is_private(self):
        self.create.return_value.choices[0].message.content = "private invalid response"
        with pymupdf.open() as pdf:
            png = pdf.new_page(width=50, height=50).get_pixmap().tobytes("png")
        response = self.upload("example.png", png)
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private", response.text)
