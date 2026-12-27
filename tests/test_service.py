"""Check the service's replies. The model is replaced, so these tests are fast."""
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from deallint import service
from deallint.findings import Finding
from deallint.model import ModelError

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
FINDING = Finding("price_mismatch", "1.1", "It is $1.25 per Share.", "$1.25", "The price is wrong.", 7)


class ServiceTest(unittest.TestCase):
    def setUp(self):
        service._sheet_terms.clear()
        self.client = TestClient(service.app, base_url="http://localhost")
        self.extract = patch.object(service, "extract_terms", return_value={}).start()
        self.check = patch.object(service, "check_agreement", return_value=[FINDING]).start()
        self.addCleanup(patch.stopall)

    def post(self, agreement=None):
        return self.client.post("/check", files={
            "agreement": agreement or (SAMPLES / "spa_1.docx").read_bytes(),
            "term_sheet": (SAMPLES / "term_sheet.docx").read_bytes(),
        })

    def test_returns_the_findings(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"findings": [{
            "type": "price_mismatch", "section": "1.1", "sentence": "It is $1.25 per Share.",
            "found": "$1.25", "message": "The price is wrong.", "paragraph": 7,
        }]})

    def test_reads_the_same_term_sheet_once(self):
        self.post()
        self.post()
        self.assertEqual((self.extract.call_count, self.check.call_count), (1, 2))

    def test_explains_what_went_wrong(self):
        self.assertEqual(self.post(b"not a Word file").status_code, 400)
        self.check.side_effect = ModelError("Could not get a reply from Ollama.")
        response = self.post()
        self.assertEqual((response.status_code, response.json()["detail"]), (503, "Could not get a reply from Ollama."))
        self.check.side_effect = ValueError("No definitions found.")
        self.assertEqual(self.post().status_code, 422)

    def test_refuses_other_host_names(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/health", headers={"host": "example.com"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
