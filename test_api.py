import json
import os
from unittest import TestCase, mock

from fastapi.testclient import TestClient

from api import app
from rag.indexer import DATA


class TestClinic(TestCase):
    client = TestClient(app)

    def test_library(self):
        result = self.client.get("/api/library")
        self.assertIn("no-store", result.headers["cache-control"])
        self.assertTrue(result.json()["sources"])
        self.assertNotIn("GOOGLE_API_KEY", result.text)
        self.assertTrue(self.client.get("/api/examples").json()[0]["sources"])

    @mock.patch("backend.generate")
    def test_local(self, writer):
        local = self.client.post("/api/analyze", data={"kind": "report", "text": "HbA1c"})
        self.assertEqual(local.json()["status"], "local")
        self.assertIn("A1C", local.json()["sources"][0]["source"])
        writer.assert_not_called()

    @mock.patch.dict(os.environ, {"GOOGLE_API_KEY": "test"})
    @mock.patch("backend.generate")
    def test_cloud(self, writer):
        writer.side_effect = lambda payload: json.dumps({"notes": [{
            "source_id": 1, "quote": payload["sources"][0]["text"], "explanation": "Test note"}]})
        data = {"kind": "symptoms", "text": "fatigue", "cloud": "true"}
        self.assertEqual(self.client.post("/api/analyze", data=data).json()["status"], "generated")
        data["text"] = "remote desktop password"
        self.assertEqual(self.client.post("/api/analyze", data=data).json()["status"], "no_match")
        writer.assert_called_once()

    def test_upload(self):
        pdf = (DATA / "medical_guidelines.pdf").read_bytes()
        data = {"kind": "report"}
        post = lambda blob: self.client.post("/api/analyze", data=data, files={"file": ("case.pdf", blob)})
        self.assertTrue(post(pdf).json()["sources"])
        self.assertEqual(post(b"invalid").status_code, 415)
        self.assertEqual(post(b"\xff\xd8\xff").status_code, 422)
        self.assertEqual(post(b"x" * 5242881).status_code, 413)
        data["text"] = "CBC"
        self.assertEqual(post(pdf).status_code, 422)

    def test_errors(self):
        for data in [{}, {"kind": "symptoms", "text": " "}, {"kind": "report", "text": "x"*24001}]:
            self.assertEqual(self.client.post("/api/analyze", data=data).status_code, 422)
        self.assertEqual(self.client.post("/api/analyze", headers={"origin":"https://other.example"}).status_code, 403)
