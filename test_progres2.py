"""Tes integrasi enam skenario melalui endpoint Flask yang sebenarnya.

Jalankan: python -m unittest -v test_progres2
"""
import unittest
from app import app

SYMPTOMS = [f"G{i:02d}" for i in range(1, 16)]


def answers_yes(*codes):
    selected = set(codes)
    return {code: "yes" if code in selected else "no" for code in SYMPTOMS}


class TestProgres2(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def consult(self, answers):
        response = self.client.post('/api/consult', json={"answers": answers})
        return response.status_code, response.get_json()

    def assert_scenario(self, yes, expected_disorders, expected_rules, expected_intermediates=()):
        code, body = self.consult(answers_yes(*yes))
        self.assertEqual(code, 200, body)
        self.assertTrue(body['inference_performed'])
        self.assertEqual({d['id'] for d in body['identified_disorders']}, set(expected_disorders))
        self.assertEqual(set(body['fired_rules']), set(expected_rules))
        self.assertEqual({f['id'] for f in body['intermediate_facts']}, set(expected_intermediates))
        return body

    def test_U01_trips(self):
        self.assert_scenario(['G01','G02','G03'], ['P01'], ['R01'])

    def test_U02_antraknosa(self):
        body=self.assert_scenario(['G04','G05','G06','G07'], ['P02'], ['R02','R03','R04'], ['F01'])
        self.assertEqual([[r['id'] for r in step['rules']] for step in body['trace']],
                         [['R02'],['R03','R04'],[]])
        self.assertEqual([r['new_fact'] for r in body['trace'][1]['rules']], [True,False])

    def test_U03_layu_bakteri(self):
        self.assert_scenario(['G08','G09','G10','G11'], ['P03'], ['R05','R06','R09'], ['F02'])

    def test_U04_tanpa_G02(self):
        self.assert_scenario(['G12','G13','G14','G15'], [], [])

    def test_U05_kosong(self):
        status, body = self.consult({})
        self.assertEqual(status, 400)
        self.assertIn('kosong', body['message'].lower())

    def test_U06_hanya_G01(self):
        self.assert_scenario(['G01'], [], [])

    def test_U04plus_p04_jalur_positif(self):
        self.assert_scenario(['G02','G12','G13','G14','G15'], ['P04'], ['R07','R08'])

    def test_legacy_validation_tetap_berfungsi(self):
        resp=self.client.post('/api/validate_input',json={'answers':{'G01':'yes'}})
        self.assertEqual(resp.status_code,200)
        self.assertFalse(resp.get_json()['inference_performed'])

if __name__=='__main__':
    unittest.main(verbosity=2)
