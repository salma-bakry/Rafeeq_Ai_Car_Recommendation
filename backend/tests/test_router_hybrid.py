"""
Tests for the hybrid router. No API calls: the LLM is replaced by a fake.
Run from the project root:  python -m unittest tests.test_router_hybrid -v
"""

import json
import unittest
from unittest import mock

from app.llm import safe_call
from app.nlu.router import route_message

NO_STATE = {}
HAS_STATE = {
    "requirements": {"max_price": 1500000, "min_seats": 5, "usage": ["family"]},
    "last_results": [101, 102, 103],
}


def fake_llm(intent, reply=None):
    """An LLM that always answers with this intent, and counts how often it was called."""
    calls = []

    def llm(prompt):
        calls.append(prompt)
        return json.dumps({"intent": intent, "reply": reply})

    llm.calls = calls
    return llm


def must_not_be_called(prompt):
    raise AssertionError("the LLM was called, but the rules were confident")


class TestRulesStayFree(unittest.TestCase):
    """Clear messages must cost zero LLM calls."""

    def test_confident_messages_never_call_the_llm(self):
        messages = [
            ("I need a Toyota under 1.5 million", NO_STATE, "search"),
            ("Toyota under 1M", NO_STATE, "search"),
            ("200k budget", NO_STATE, "search"),
            ("Make it cheaper", HAS_STATE, "refine"),
            ("Only SUVs please", HAS_STATE, "refine"),
            ("Is the first one automatic?", HAS_STATE, "question"),
            ("Compare the first two cars", HAS_STATE, "compare"),
            ("hi", NO_STATE, "smalltalk"),
            ("Thanks, that's helpful!", HAS_STATE, "smalltalk"),
            ("عايزة عربية أرخص", HAS_STATE, "refine"),
        ]
        for message, state, expected in messages:
            with self.subTest(message=message):
                result = route_message(message, state, llm=must_not_be_called)
                self.assertEqual(result["action"], expected)
                self.assertFalse(result["used_llm"])


class TestFallbackIsUsedWhenUnsure(unittest.TestCase):

    def test_unmatched_message_calls_llm_exactly_once(self):
        llm = fake_llm("smalltalk", "Hi! Tell me what kind of car you need.")
        result = route_message("hmm", NO_STATE, llm=llm)
        self.assertEqual(len(llm.calls), 1)
        self.assertTrue(result["used_llm"])
        self.assertEqual(result["action"], "smalltalk")
        self.assertEqual(
            result["reply"], "Hi! Tell me what kind of car you need."
        )

    def test_conflicting_rules_call_llm(self):
        # matches a question rule ("the first one") AND a search rule ("car")
        llm = fake_llm("question")
        result = route_message(
            "Is the first one a good car?", HAS_STATE, llm=llm
        )
        self.assertEqual(len(llm.calls), 1)
        self.assertEqual(result["action"], "question")

    def test_prompt_contains_the_message_and_the_real_state(self):
        llm = fake_llm("clarify", "What is your budget?")
        route_message("what about the other thing", HAS_STATE, llm=llm)
        prompt = llm.calls[0]
        self.assertIn("what about the other thing", prompt)
        self.assertIn("Active search: yes", prompt)
        self.assertIn("Cars shown so far: 3", prompt)


class TestLLMAnswerIsChecked(unittest.TestCase):
    """The LLM's answer is never trusted blindly."""

    def test_refine_without_a_search_becomes_search(self):
        result = route_message("hmm", NO_STATE, llm=fake_llm("refine"))
        self.assertEqual(result["action"], "search")

    def test_search_with_an_active_search_becomes_refine(self):
        result = route_message("hmm", HAS_STATE, llm=fake_llm("search"))
        self.assertEqual(result["action"], "refine")

    def test_compare_with_fewer_than_two_results_becomes_clarify(self):
        state = {"requirements": {"max_price": 1000000}, "last_results": [7]}
        result = route_message("hmm", state, llm=fake_llm("compare"))
        self.assertEqual(result["action"], "clarify")

    def test_reply_with_digits_is_dropped(self):
        result = route_message(
            "hmm", NO_STATE, llm=fake_llm("clarify", "How about 900000 EGP?")
        )
        self.assertEqual(result["action"], "clarify")
        self.assertIsNone(result["reply"])

    def test_reply_is_dropped_for_intents_that_should_not_have_one(self):
        result = route_message(
            "hmm", HAS_STATE, llm=fake_llm("question", "The Tucson is great")
        )
        self.assertIsNone(result["reply"])

    def test_arabic_reply_to_arabic_message_is_kept(self):
        reply = "أهلاً! قولّي إيه نوع العربية اللي محتاجها؟"
        result = route_message(
            "ممم", NO_STATE, llm=fake_llm("smalltalk", reply)
        )
        self.assertEqual(result["action"], "smalltalk")
        self.assertEqual(result["reply"], reply)

    def test_arabic_reply_to_english_message_is_dropped(self):
        # found in the live test: "I don't know" got an Arabic reply
        result = route_message(
            "I don't know",
            NO_STATE,
            llm=fake_llm("clarify", "مش فاهم قصدك، ممكن توضحلي؟"),
        )
        self.assertEqual(result["action"], "clarify")
        self.assertIsNone(result["reply"])

    def test_english_reply_to_arabic_message_is_dropped(self):
        result = route_message(
            "ممم",
            NO_STATE,
            llm=fake_llm("clarify", "What are you looking for?"),
        )
        self.assertEqual(result["action"], "clarify")
        self.assertIsNone(result["reply"])

    def test_english_reply_to_english_message_is_kept(self):
        result = route_message(
            "I don't know",
            NO_STATE,
            llm=fake_llm("clarify", "What kind of car are you looking for?"),
        )
        self.assertEqual(
            result["reply"], "What kind of car are you looking for?"
        )


class TestLLMFailures(unittest.TestCase):
    """Bad or missing answers fall back to the rules. Nothing crashes."""

    def check_falls_back(self, llm):
        result = route_message("I don't know", NO_STATE, llm=llm)
        self.assertEqual(result["action"], "clarify")  # the rule-based answer
        self.assertTrue(result["used_llm"])
        self.assertTrue(result["llm_failed"])
        self.assertIsNone(result["reply"])

    def test_api_unreachable(self):
        self.check_falls_back(lambda prompt: None)

    def test_not_json(self):
        self.check_falls_back(lambda prompt: "sorry, I cannot help")

    def test_json_but_not_a_dict(self):
        self.check_falls_back(lambda prompt: "[1, 2, 3]")

    def test_unknown_intent(self):
        self.check_falls_back(
            lambda prompt: json.dumps({"intent": "buy_now", "reply": None})
        )

    def test_json_inside_code_fences_is_accepted(self):
        llm = (
            lambda prompt: '```json\n{"intent": "smalltalk", "reply": "Hello!"}\n```'
        )
        result = route_message("hmm", NO_STATE, llm=llm)
        self.assertEqual(result["action"], "smalltalk")
        self.assertFalse(result["llm_failed"])


class TestSafeCallLLM(unittest.TestCase):

    def setUp(self):
        patcher = mock.patch.object(
            safe_call.time, "sleep"
        )  # do not really wait
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)

    def test_retries_then_succeeds(self):
        good = mock.Mock(text='{"ok": true}')
        with mock.patch.object(
            safe_call.gemini_client,
            "call_llm",
            side_effect=[ConnectionError("ssl"), RuntimeError("503"), good],
        ) as m:
            self.assertEqual(safe_call.safe_call_llm("p"), '{"ok": true}')
            self.assertEqual(m.call_count, 3)

    def test_returns_none_when_every_attempt_fails(self):
        with mock.patch.object(
            safe_call.gemini_client,
            "call_llm",
            side_effect=ConnectionError("down"),
        ) as m:
            self.assertIsNone(safe_call.safe_call_llm("p"))
            self.assertEqual(m.call_count, 3)


if __name__ == "__main__":
    unittest.main()
