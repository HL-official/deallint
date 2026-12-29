"""Check the service's replies. The model is replaced, so these tests are fast."""
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from deallint import service
from deallint.comparison import TermResult
from deallint.findings import Finding, Source
from deallint.model import ModelError

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
RULE = Finding("undefined_term", "3.6", "It is a Bad Effect.", "Bad Effect", "It is never defined.", 9)
TERM = Finding(
    "price_mismatch", "1.1", "It is $1.25 per Share.", "$1.25", "The price is wrong.", 7,
    fix="$1.20", sources=[Source("Term sheet", "Price: $1.20", "$1.20")],
)
RESULT = TermResult("price_per_share", "differs", "$1.20", "$1.25")


class ServiceTest(unittest.TestCase):
    def setUp(self):
        service._sheet_terms.clear()
        self.client = TestClient(service.app, base_url="http://localhost")
        self.extract = patch.object(service, "extract_terms", return_value={}).start()
        self.rules = patch.object(service, "check_rules", return_value=[RULE]).start()
        self.terms = patch.object(service, "check_terms", return_value=([TERM], [RESULT])).start()
        self.addCleanup(patch.stopall)

    def post(self, path, agreement=None):
        files = {"agreement": agreement or (SAMPLES / "spa_1.docx").read_bytes()}
        if path == "/check/terms":
            files["term_sheet"] = (SAMPLES / "term_sheet.docx").read_bytes()
        return self.client.post(path, files=files)

    def test_returns_the_rule_findings_without_the_model(self):
        response = self.post("/check/rules")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"findings": [{
            "type": "undefined_term", "section": "3.6", "sentence": "It is a Bad Effect.",
            "found": "Bad Effect", "message": "It is never defined.", "paragraph": 9,
            "fix": None, "sources": [], "term": "",
        }]})
        self.extract.assert_not_called()
        self.terms.assert_not_called()

    def test_returns_the_term_findings_with_fix_and_sources(self):
        finding = self.post("/check/terms").json()["findings"][0]
        self.assertEqual(finding["fix"], "$1.20")
        self.assertEqual(finding["sources"], [{"label": "Term sheet", "sentence": "Price: $1.20", "words": "$1.20"}])

    def test_returns_how_each_term_compares(self):
        self.assertEqual(self.post("/check/terms").json()["terms"], [
            {"name": "price_per_share", "status": "differs", "term_sheet": "$1.20", "agreement": "$1.25"},
        ])

    def test_reads_the_same_term_sheet_once(self):
        self.post("/check/terms")
        self.post("/check/terms")
        self.assertEqual((self.extract.call_count, self.terms.call_count), (1, 2))

    def test_asks_the_model_once_for_the_same_text(self):
        service._answers.clear()
        with patch.object(service, "ask_model", side_effect=lambda prompt, schema: {"read": prompt}) as model:
            self.assertEqual(service.ask_once("part 1", {}), service.ask_once("part 1", {}))
            service.ask_once("part 2, edited", {})
        self.assertEqual(model.call_count, 2)

    def test_explains_what_went_wrong(self):
        for path in ("/check/rules", "/check/terms"):
            self.assertEqual(self.post(path, b"not a Word file").status_code, 400)
        self.terms.side_effect = ModelError("Could not get a reply from Ollama.")
        response = self.post("/check/terms")
        self.assertEqual((response.status_code, response.json()["detail"]), (503, "Could not get a reply from Ollama."))
        self.rules.side_effect = ValueError("No definitions found.")
        self.assertEqual(self.post("/check/rules").status_code, 422)

    def test_refuses_other_host_names(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/health", headers={"host": "example.com"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
