import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from backend import analyze
from rag import indexer
from rag.retrieve import search
from utils.pdf_utils import extract_text_from_pdf


class TestRAG(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = indexer.load_store(indexer.fingerprint())

    def test_pdf(self):
        text = extract_text_from_pdf((indexer.DATA / "medical_guidelines.pdf").read_bytes())
        self.assertIn("ECG", text)
        hits = search(self.store, "ECG")
        self.assertTrue(any("p. 2" in h.passage.source for h in hits))

    def test_late_report_match(self):
        text = "placeholder " * 250 + "HbA1c"
        self.assertTrue(any("A1C" in h.passage.source for h in search(self.store, text)))

    def test_no_retrieval_no_call(self):
        writer = mock.Mock()
        result = analyze(self.store, "reset my password", "symptoms", writer)
        self.assertEqual(result.status, "no_match")
        writer.assert_not_called()

    def test_grounded_prompt(self):
        for kind, query in [("report", "CBC and platelets"), ("symptoms", "headache")]:
            writer = mock.Mock(side_effect=lambda payload: json.dumps({"notes": [{
                "source_id": 1, "quote": payload["sources"][0]["text"],
                "explanation": "Example note"}]}))
            result = analyze(self.store, query, kind, writer)
            self.assertEqual(result.status, "generated")
            payload = writer.call_args.args[0]
            self.assertEqual(payload["kind"], kind)
            self.assertEqual(payload["sources"][0]["text"], result.hits[0].passage.text)

    def test_invalid_citation(self):
        for source_id, quote in [(0, "thyroid-stimulating hormone"), (99, "thyroid-stimulating hormone"),
                                 (1, "not a real supporting quote")]:
            draft = json.dumps({"notes": [{"source_id": source_id, "quote": quote,
                                           "explanation": "test"}]})
            result = analyze(self.store, "TSH", "report", lambda _: draft)
            self.assertEqual(result.status, "invalid")
            self.assertFalse(result.notes)

    def test_failures(self):
        for answer, status in [("bad json", "invalid"), ('{"notes":[]}', "abstained")]:
            result = analyze(self.store, "CBC", "report", lambda _: answer)
            self.assertEqual(result.status, status)
        result = analyze(self.store, "CBC", "report", mock.Mock(side_effect=TimeoutError))
        self.assertEqual(result.status, "provider_error")
        self.assertTrue(result.hits)

    def test_cache(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.npz"
            with mock.patch.object(indexer, "CACHE", path):
                path.write_bytes(b"broken")
                version = indexer.fingerprint()
                store = indexer.load_store(version)
                with mock.patch.object(indexer, "build_index") as build:
                    self.assertEqual(store.docs, indexer.load_store(version).docs)
                    build.assert_not_called()
                    indexer.load_store("changed")
                    build.assert_called_once()

    def test_input_limits(self):
        for value in [" ", "a" * 24001]:
            with self.assertRaises(ValueError):
                analyze(self.store, value, "report")

    def test_streamlit_local(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(indexer.ROOT / "app.py"), default_timeout=90).run()
        app.text_area[0].input("headache")
        app.button[0].click().run()
        self.assertFalse(app.exception or app.error)
        self.assertTrue(any("handbook" in item.value for item in app.text))
        app.radio[0].set_value("Report").run()
        app.text_area[0].input("TSH")
        app.button[0].click().run()
        self.assertFalse(app.exception or app.error)
        self.assertTrue(any("MedlinePlus" in item.value for item in app.text))

    def test_streamlit_cloud(self):
        from streamlit.testing.v1 import AppTest
        with mock.patch.dict("os.environ", {"GOOGLE_API_KEY": "stub"}), mock.patch("backend.generate") as writer:
            writer.side_effect = lambda payload: json.dumps({"notes": [{
                "source_id": 1, "quote": payload["sources"][0]["text"],
                "explanation": "Test explanation"}]})
            app = AppTest.from_file(str(indexer.ROOT / "app.py"), default_timeout=90).run()
            app.checkbox[0].check().run()
            app.text_area[0].input("headache")
            app.button[0].click().run()
            self.assertFalse(app.exception or app.error)
            writer.assert_called_once()
            self.assertTrue(any("Test explanation [1]" in item.value for item in app.text))
