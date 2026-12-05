"""Empat skenario yang sesuai dengan Tabel Pengujian Progres 1."""
import unittest
from app import app


class TestValidasiMasukan(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def post(self, answers):
        return self.client.post("/api/validate_input", json={"answers": answers})

    def test_1_valid_g01_yes(self):
        response = self.post({"G01": "yes"})
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["active_facts"], ["G01"])
        self.assertEqual(data["answers"]["G02"], "unknown")
        self.assertFalse(data["inference_performed"])

    def test_2_empty_answers(self):
        response = self.post({})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["status"], "error")

    def test_3_unknown_symptom_code(self):
        response = self.post({"G99": "yes"})
        self.assertEqual(response.status_code, 400)

    def test_4_boolean_is_not_string(self):
        response = self.post({"G01": False})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
