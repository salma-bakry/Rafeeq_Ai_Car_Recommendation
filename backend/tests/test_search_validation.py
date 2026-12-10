import unittest

from app.nlu.intent_rules import has_usable_requirements, get_search_status


class TestSearchValidation(unittest.TestCase):

    def test_empty_requirements(self):
        requirements = {
            "max_price": None,
            "min_price": None,
            "min_seats": None,
            "brand": None,
            "body_type": None,
            "transmission": None,
            "condition": None,
            "fuel_type": None,
            "usage": [],
        }
        self.assertFalse(has_usable_requirements(requirements))

    def test_requirements_with_budget(self):
        requirements = {"max_price": 1500000, "usage": []}
        self.assertTrue(has_usable_requirements(requirements))

    def test_requirements_with_usage(self):
        requirements = {"usage": ["family"]}
        self.assertTrue(has_usable_requirements(requirements))

    def test_no_results(self):
        self.assertEqual(get_search_status([]), "no_match")

    def test_one_result(self):
        self.assertEqual(get_search_status([{"car_id": 1}]), "few_results")

    def test_two_results(self):
        self.assertEqual(
            get_search_status([{"car_id": 1}, {"car_id": 2}]), "few_results"
        )

    def test_three_results(self):
        self.assertEqual(
            get_search_status([{"car_id": 1}, {"car_id": 2}, {"car_id": 3}]),
            "enough_results",
        )


if __name__ == "__main__":
    unittest.main()
