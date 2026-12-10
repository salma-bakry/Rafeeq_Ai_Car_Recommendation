import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.nlu.requirements import get_empty_requirements
from app.nlu.followup import update_requirements


class TestFollowup(unittest.TestCase):

    def setUp(self):
        self.previous = get_empty_requirements()
        self.previous.update(
            {
                "brand": "Toyota",
                "max_price": 1500000,
                "min_seats": 5,
                "usage": ["family"],
            }
        )

    @patch("app.llm.gemini_client.call_llm")
    def test_cheaper_preserves_previous_requirements(self, mock_llm):
        updated = self.previous.copy()
        updated["max_price"] = 1300000

        mock_llm.return_value = SimpleNamespace(text=json.dumps(updated))

        result = update_requirements(self.previous, "Make it cheaper")

        self.assertEqual(result["max_price"], 1300000)
        self.assertEqual(result["brand"], "Toyota")
        self.assertEqual(result["min_seats"], 5)
        self.assertIn("family", result["usage"])

    @patch("app.llm.gemini_client.call_llm")
    def test_change_budget(self, mock_llm):
        updated = self.previous.copy()
        updated["max_price"] = 2000000

        mock_llm.return_value = SimpleNamespace(text=json.dumps(updated))

        result = update_requirements(self.previous, "Make my budget 2 million")

        self.assertEqual(result["max_price"], 2000000)
        self.assertEqual(result["brand"], "Toyota")

    @patch("app.llm.gemini_client.call_llm")
    def test_add_new_preference(self, mock_llm):
        updated = self.previous.copy()
        updated["usage"] = ["family", "space"]

        mock_llm.return_value = SimpleNamespace(text=json.dumps(updated))

        result = update_requirements(self.previous, "I need more space")

        self.assertEqual(set(result["usage"]), {"family", "space"})
        self.assertEqual(result["brand"], "Toyota")

    @patch("app.llm.gemini_client.call_llm")
    def test_remove_brand(self, mock_llm):
        updated = self.previous.copy()
        updated["brand"] = None

        mock_llm.return_value = SimpleNamespace(text=json.dumps(updated))

        result = update_requirements(self.previous, "Forget the brand")

        self.assertIsNone(result["brand"])
        self.assertEqual(result["max_price"], 1500000)

    @patch("app.llm.gemini_client.call_llm")
    def test_question_does_not_change_requirements(self, mock_llm):
        mock_llm.return_value = SimpleNamespace(text=json.dumps(self.previous))

        result = update_requirements(
            self.previous, "What is the trunk capacity of the Tucson?"
        )

        self.assertEqual(result, self.previous)

    @patch("app.llm.gemini_client.call_llm")
    def test_arabic_followup(self, mock_llm):
        updated = self.previous.copy()
        updated["usage"] = ["family", "space"]

        mock_llm.return_value = SimpleNamespace(text=json.dumps(updated))

        result = update_requirements(self.previous, "عايزة مساحة أكبر")

        self.assertIn("space", result["usage"])
        self.assertEqual(result["brand"], "Toyota")

    @patch("app.llm.gemini_client.call_llm")
    def test_new_search_starts_fresh(self, mock_llm):
        fresh = get_empty_requirements()
        fresh.update({"brand": "Hyundai", "max_price": 2000000})

        mock_llm.return_value = SimpleNamespace(text=json.dumps(fresh))

        result = update_requirements(
            self.previous,
            "Forget the previous search. I want a Hyundai under 2 million.",
        )

        self.assertEqual(result["brand"], "Hyundai")
        self.assertEqual(result["max_price"], 2000000)
        self.assertIsNone(result["min_seats"])
        self.assertEqual(result["usage"], [])


if __name__ == "__main__":
    unittest.main()
