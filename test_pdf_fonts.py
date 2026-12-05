"""Regression tests for PDF font readiness and response metadata."""
import unittest
from app import app, PDF_FONTS, pdf_font_diagnostics


class TestPDFFonts(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_font_diagnostic_has_five_expected_faces(self):
        response = self.client.get("/api/pdf-fonts")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(set(data["fonts"]), set(PDF_FONTS))
        self.assertEqual(data["mode"], "embedded" if data["all_fonts_ready"] else "fallback")
        for font in data["fonts"].values():
            self.assertIn("active_font", font)
            self.assertIn("embedded", font)

    def test_pdf_has_mode_header_and_is_valid(self):
        answer = {"answers": {"G01": "yes", "G02": "yes"}}
        response = self.client.post("/api/consult/pdf", json=answer)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data.startswith(b"%PDF-"))
        self.assertEqual(response.headers.get("X-Cabai-PDF-Font-Mode"),
                         pdf_font_diagnostics()["mode"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
