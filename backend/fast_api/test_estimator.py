import unittest

from fastapi.testclient import TestClient

from fast_api.main import app


ENDPOINT = "/api/price-estimate/fast/"


class PriceEstimatorTest(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(app))
        self.base_payload = {
            "mrp": 10000,
            "age_months": 0,
            "condition": "LIKE_NEW",
        }

    def test_base_estimate_and_range(self):
        response = self.client.post(ENDPOINT, json=self.base_payload)

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            response.json(),
            {"estimate": 8000, "low": 7440, "high": 8560},
        )

    def test_condition_accessory_and_defect_adjustments(self):
        payload = {
            **self.base_payload,
            "condition": "GOOD",
            "accessories": ["charger", "bill"],
            "defects": ["screen"],
        }

        response = self.client.post(ENDPOINT, json=payload)

        self.assertEqual(response.status_code, 200, response.text)
        # 10,000 ├ù 0.80 ├ù 0.75 + 200 + 200 ΓêÆ 1,500 = 4,900.
        self.assertEqual(
            response.json(),
            {"estimate": 4900, "low": 4557, "high": 5243},
        )

    def test_older_device_is_valued_lower(self):
        new_response = self.client.post(ENDPOINT, json=self.base_payload)
        older_response = self.client.post(
            ENDPOINT,
            json={**self.base_payload, "age_months": 24},
        )

        self.assertEqual(new_response.status_code, 200, new_response.text)
        self.assertEqual(older_response.status_code, 200, older_response.text)
        self.assertLess(
            older_response.json()["estimate"],
            new_response.json()["estimate"],
        )

    def test_estimate_has_a_floor(self):
        response = self.client.post(
            ENDPOINT,
            json={
                **self.base_payload,
                "age_months": 240,
                "condition": "GOOD",
                "defects": ["screen", "battery", "camera", "speaker", "body"],
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["estimate"], 500)

    def test_duplicate_accessory_does_not_increase_estimate(self):
        single = self.client.post(
            ENDPOINT,
            json={**self.base_payload, "accessories": ["charger"]},
        )
        repeated = self.client.post(
            ENDPOINT,
            json={**self.base_payload, "accessories": ["charger", "charger"]},
        )

        self.assertEqual(single.status_code, 200, single.text)
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(single.json(), repeated.json())

    def test_invalid_input_returns_422(self):
        invalid_values = (
            {"mrp": 0},
            {"mrp": 10_000_001},
            {"age_months": -1},
            {"age_months": 241},
            {"condition": "UNKNOWN"},
            {"accessories": ["unsupported"]},
            {"defects": ["unsupported"]},
        )

        for invalid_value in invalid_values:
            with self.subTest(invalid_value=invalid_value):
                response = self.client.post(
                    ENDPOINT,
                    json={**self.base_payload, **invalid_value},
                )
                self.assertEqual(response.status_code, 422, response.text)
