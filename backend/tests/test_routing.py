import unittest

from app.nlu.intent_rules import decide_action


class TestDecisionRouting(unittest.TestCase):

    def test_search(self):
        self.assertEqual(
            decide_action("I need a Toyota under 1.5 million", {}), "search"
        )

    def test_refine_with_existing_requirements(self):
        state = {"requirements": {"max_price": 1500000, "usage": ["family"]}}

        self.assertEqual(decide_action("Make it cheaper", state), "refine")

    def test_refine_without_existing_requirements(self):
        self.assertEqual(decide_action("Make it cheaper", {}), "clarify")

    def test_compare_with_previous_results(self):
        state = {"last_results": [{"car_id": 1}, {"car_id": 2}]}

        self.assertEqual(
            decide_action("Compare the first two cars", state), "compare"
        )

    def test_compare_without_previous_results(self):
        self.assertEqual(
            decide_action("Compare the first two cars", {}), "clarify"
        )

    def test_question(self):
        self.assertEqual(
            decide_action("What is the Tucson trunk capacity?", {}), "question"
        )

    def test_smalltalk(self):
        self.assertEqual(decide_action("Hi, how are you?", {}), "smalltalk")

    def test_unclear(self):
        self.assertEqual(decide_action("I don't know", {}), "clarify")


if __name__ == "__main__":
    unittest.main()
