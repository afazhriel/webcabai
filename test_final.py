"""Skenario final: aturan, multi-hasil, invalid, dan ekspor PDF."""
import json
import unittest
from pathlib import Path
from app import app

ROOT = Path(__file__).resolve().parent
CASES = json.loads((ROOT / "data" / "final_test_cases.json").read_text(encoding="utf-8"))
SYMPTOMS = [f"G{i:02d}" for i in range(1, 16)]


def make_answers(case):
    if case.get("empty"):
        return {}
    if "invalid" in case:
        return case["invalid"]
    return {code: ("yes" if code in case["yes"] else "no") for code in SYMPTOMS}


class TestFinalCases(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client=app.test_client()

    def test_all_final_cases(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                response=self.client.post("/api/consult",json={"answers":make_answers(case)})
                self.assertEqual(response.status_code,case.get("http",200))
                body=response.get_json()
                if response.status_code==400:
                    self.assertEqual(body["status"],"error")
                    self.assertIn("message",body)
                    continue
                self.assertEqual({p["id"] for p in body["identified_disorders"]},set(case["p"]))
                self.assertEqual(set(body["fired_rules"]),set(case["rules"]))
                self.assertEqual({f["id"] for f in body["intermediate_facts"]},set(case["intermediate"]))
                self.assertTrue(body["inference_performed"])

    def test_U02_trace_rounds(self):
        case=next(c for c in CASES if c["id"]=="U02")
        response=self.client.post("/api/consult",json={"answers":make_answers(case)})
        rounds=[[r["id"] for r in t["rules"]] for t in response.get_json()["trace"]]
        self.assertEqual(rounds,[["R02"],["R03","R04"],[]])

    def test_pdf_success(self):
        case=next(c for c in CASES if c["id"]=="U02")
        response=self.client.post("/api/consult/pdf",json={"answers":make_answers(case)})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.mimetype,"application/pdf")
        self.assertTrue(response.data.startswith(b"%PDF-"))
        self.assertGreater(len(response.data),2000)
        self.assertIn("attachment",response.headers["Content-Disposition"])

    def test_pdf_rejects_empty(self):
        response=self.client.post("/api/consult/pdf",json={"answers":{}})
        self.assertEqual(response.status_code,400)

    def test_multi_result_explicit(self):
        case=next(c for c in CASES if c["id"]=="U07")
        body=self.client.post("/api/consult",json={"answers":make_answers(case)}).get_json()
        self.assertEqual({d["id"] for d in body["identified_disorders"]},{"P01","P02"})


if __name__=="__main__":
    unittest.main(verbosity=2)
