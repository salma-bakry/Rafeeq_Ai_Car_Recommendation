import unittest

from app.nlu.intent_rules import classify_message


class TestDecision(unittest.TestCase):

    def test_new_search(self):
        self.assertEqual(
            classify_message("I need a Toyota under 1.5 million"), "search"
        )

    def test_followup_refinement(self):
        self.assertEqual(classify_message("Make it cheaper"), "refine")

    def test_car_question(self):
        self.assertEqual(
            classify_message("What is the Tucson trunk capacity?"), "question"
        )

    def test_question_about_previous_result(self):
        self.assertEqual(
            classify_message("How much is the second one?"), "question"
        )

    def test_comparison(self):
        self.assertEqual(
            classify_message("Compare the first two cars"), "compare"
        )

    def test_smalltalk(self):
        self.assertEqual(classify_message("Hi, how are you?"), "smalltalk")

    def test_arabic_refinement(self):
        self.assertEqual(classify_message("عايزة عربية أرخص"), "refine")

    def test_arabic_comparison(self):
        self.assertEqual(classify_message("قارن أول عربيتين"), "compare")

    def test_arabic_question(self):
        self.assertEqual(classify_message("سعة شنطة التوسان كام؟"), "question")

    def test_arabic_search(self):
        self.assertEqual(
            classify_message("عايزة تويوتا في حدود مليون ونص"), "search"
        )

    def test_unclear_message(self):
        self.assertEqual(classify_message("I don't know"), "unclear")


if __name__ == "__main__":
    unittest.main()
