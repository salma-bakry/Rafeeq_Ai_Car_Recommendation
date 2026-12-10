"""
Tests for respond(state, message): the one function the FastAPI backend will call.
No API calls: the LLM, the extractor and the follow-up updater are replaced by fakes.
Run from the project root:    python -m unittest tests.test_respond -v
"""

import copy
import json
import unittest
from unittest import mock

from app.answering import replies
from app.llm import safe_call
from app.nlu.requirements import get_empty_requirements
from app.answering.facts import build_facts
from app.answering.grounding import check_against_facts, detect_language
from app.llm.safe_call import RateLimiter
from app.recommendation.recommender import recommend
from app.chat.respond import build_card_rows, respond

FAMILY = {"max_price": 1_500_000, "min_seats": 5, "usage": ["family"]}


def reqs(**fields):
    r = get_empty_requirements()
    r.update(fields)
    return r


class Fakes:
    """Counts every call, so the tests can check the number of LLM calls per message."""

    def __init__(self, llm_down=False, extract_error=None, update_error=None):
        self.llm_calls = self.extract_calls = self.update_calls = 0
        self.llm_down, self.extract_error, self.update_error = (
            llm_down,
            extract_error,
            update_error,
        )

    def llm(self, prompt):
        self.llm_calls += 1
        if self.llm_down:
            return None
        if "explanation writer" in prompt:  # the per-car texts
            facts = json.loads(
                prompt.split("FACTS (the only information you may use):")[1]
                .split("WHAT TO WRITE")[0]
                .strip()
            )
            ar = "Arabic" in prompt.split("FACTS")[0]
            cars = []
            for c in facts["cars"]:
                why = (
                    f"الاختيار رقم {c['position']} فيها {c['seats']} مقاعد وشنطة {c['trunk_capacity_l']} لتر."
                    if ar
                    else f"Option {c['position']} suits you with {c['seats']} seats and a {c['trunk_capacity_l']} L trunk."
                )
                cars.append({"position": c["position"], "why": why})
            return json.dumps({"cars": cars}, ensure_ascii=False)
        if "router of a car" in prompt:  # the unsure-message router
            return json.dumps(
                {
                    "intent": "clarify",
                    "reply": "What kind of car are you looking for?",
                }
            )
        return None  # factual questions: Python answer

    def extract(self, message):
        self.extract_calls += 1
        if self.extract_error:
            raise self.extract_error
        text = message.lower()
        if "family" in text or "عائلية" in message:
            return reqs(**FAMILY)
        if "200k" in text:
            return reqs(max_price=200_000)
        if "bmw pickup" in text:
            return reqs(brand="BMW", body_type="Pickup")
        return reqs()

    def update(self, previous, message):
        self.update_calls += 1
        if self.update_error:
            raise self.update_error
        new = dict(previous)
        if "cheaper" in message.lower() or "أرخص" in message:
            new["max_price"] = (
                round(previous["max_price"] * 0.85 / 50_000) * 50_000
            )
        return new


def run(state, message, fakes=None, **kw):
    fakes = fakes or Fakes(**kw)
    out = respond(
        state,
        message,
        llm=fakes.llm,
        extract=fakes.extract,
        update=fakes.update,
    )
    return out, fakes


def searched(message="I need a family car under 1.5 million with 5 seats"):
    out, _ = run({}, message)
    return out["state"]


class TestFirstSearch(unittest.TestCase):

    def test_the_whole_contract(self):
        out, fakes = run(
            {}, "I need a family car under 1.5 million with 5 seats"
        )
        self.assertEqual(
            set(out), {"reply", "cars", "requirements", "state", "meta"}
        )
        self.assertIn("I found 5 cars", out["reply"])
        self.assertEqual(len(out["cars"]), 5)
        self.assertEqual(
            out["state"]["last_results"], [c["car_id"] for c in out["cars"]]
        )
        self.assertEqual(out["requirements"], reqs(**FAMILY))
        self.assertEqual(out["state"]["requirements"], out["requirements"])
        self.assertEqual(out["meta"]["action"], "search")
        self.assertEqual(out["meta"]["llm_calls"], 2)  # extractor + explanation
        self.assertEqual((fakes.extract_calls, fakes.update_calls), (1, 0))
        self.assertIsNone(out["meta"]["error"])
        json.dumps(out)  # plain Python, ready for the API

    def test_cars_are_full_rows_ready_for_the_cards(self):
        out, _ = run({}, "I need a family car under 1.5 million with 5 seats")
        for key in [
            "car_id",
            "brand",
            "model",
            "trim",
            "year",
            "condition",
            "price_egp",
            "seats",
            "trunk_capacity_l",
            "airbags",
            "horsepower",
            "fuel_consumption",
            "fuel_consumption_unit",
            "transmission",
            "fuel_type",
            "body_type",
            "over_budget_pct",
        ]:
            self.assertIn(key, out["cars"][0])

    def test_the_over_budget_car_is_flagged_everywhere_and_only_once(self):
        out, _ = run({}, "I need a family car under 1.5 million with 5 seats")
        flagged = [c for c in out["cars"] if c["over_budget_pct"] > 0]
        self.assertEqual(len(flagged), 1)
        self.assertAlmostEqual(flagged[0]["over_budget_pct"], 0.3)
        self.assertEqual(out["reply"].count("Over budget"), 1)

    def test_the_reply_is_grounded(self):
        out, _ = run({}, "I need a family car under 1.5 million with 5 seats")
        facts = build_facts(out["requirements"], recommend(out["requirements"]))
        self.assertTrue(check_against_facts(out["reply"], facts)["ok"])

    def test_the_input_state_is_not_modified(self):
        state = searched()
        before = copy.deepcopy(state)
        run(state, "make it cheaper")
        self.assertEqual(state, before)


class TestStateIsolation(unittest.TestCase):

    def test_the_returned_state_is_never_the_same_object_as_the_input(self):
        state = searched()
        for message in [
            "How much is the second one?",
            "Compare the first two",
            "hi",
            "   ",
        ]:
            with self.subTest(message=message):
                out, _ = run(state, message)
                self.assertIsNot(out["state"], state)
                self.assertIsNot(
                    out["state"]["last_results"], state["last_results"]
                )
                out["state"]["last_results"].append(
                    999
                )  # the caller changes its copy...
                self.assertNotIn(
                    999, state["last_results"]
                )  # ...the original is untouched


class TestOverBudgetInCards(unittest.TestCase):

    def test_how_far_over_the_budget_is_each_card(self):
        # car 28 costs 2,300,000 EGP
        self.assertEqual(
            build_card_rows([28], {"max_price": 2_300_000})[0][
                "over_budget_pct"
            ],
            0.0,
        )  # exactly on budget
        self.assertEqual(
            build_card_rows([28], {})[0]["over_budget_pct"], 0.0
        )  # no budget given
        self.assertAlmostEqual(
            build_card_rows([28], {"max_price": 2_200_000})[0][
                "over_budget_pct"
            ],
            4.5,
        )
        # more than the +10% the recommender allows is never flagged as "over budget by x%"
        self.assertEqual(
            build_card_rows([28], {"max_price": 1_500_000})[0][
                "over_budget_pct"
            ],
            0.0,
        )


class TestFollowUps(unittest.TestCase):

    def test_cheaper_updates_the_requirements_and_thebuild_card_rows(self):
        state = searched()
        out, fakes = run(state, "make it cheaper")
        self.assertEqual(out["meta"]["action"], "refine")
        self.assertEqual(out["requirements"]["max_price"], 1_300_000)
        self.assertEqual(out["requirements"]["min_seats"], 5)
        self.assertEqual(
            out["state"]["last_results"], [c["car_id"] for c in out["cars"]]
        )
        self.assertNotEqual(out["state"]["last_results"], state["last_results"])
        self.assertEqual((fakes.update_calls, fakes.extract_calls), (1, 0))
        self.assertEqual(out["meta"]["llm_calls"], 2)

    def test_a_change_that_changes_nothing(self):
        state = searched()
        fakes = Fakes()
        out = respond(
            state,
            "make it cheaper",
            llm=fakes.llm,
            extract=fakes.extract,
            update=lambda previous, message: dict(previous),
        )
        self.assertEqual(out["reply"], replies.nothing_changed("en"))
        self.assertEqual(out["cars"], [])
        self.assertEqual(out["state"], state)

    def test_removing_everything_asks_for_more_information(self):
        state = searched()
        fakes = Fakes()
        out = respond(
            state,
            "make it cheaper",
            llm=fakes.llm,
            extract=fakes.extract,
            update=lambda previous, message: reqs(),
        )
        self.assertEqual(out["reply"], replies.ask_more_info("en"))
        self.assertEqual(out["cars"], [])


class TestQuestionsAndComparison(unittest.TestCase):

    def test_a_question_about_a_shown_car_keeps_the_state(self):
        state = searched()
        out, fakes = run(state, "How much is the second one?")
        second = out["state"]["last_results"][1]
        self.assertEqual(out["state"], state)
        self.assertEqual(out["cars"], [])
        self.assertEqual(out["meta"]["action"], "question")
        from app.catalog.retrieval import get_rows

        self.assertIn(
            f"{get_rows([second])[0]['price_egp']:,} EGP", out["reply"]
        )
        self.assertEqual((fakes.extract_calls, fakes.update_calls), (0, 0))

    def test_which_one_is_the_cheapest_costs_no_llm_call(self):
        state = searched()
        out, fakes = run(state, "Which one is the cheapest?")
        self.assertEqual(
            (out["meta"]["action"], fakes.llm_calls), ("question", 0)
        )
        self.assertIn("cheapest", out["reply"])

    def test_compare_returns_the_twobuild_card_rows(self):
        state = searched()
        out, fakes = run(state, "Compare the first two")
        self.assertEqual(out["meta"]["action"], "compare")
        self.assertEqual(
            [c["car_id"] for c in out["cars"]], state["last_results"][:2]
        )
        self.assertEqual(out["state"], state)
        self.assertEqual(fakes.llm_calls, 0)
        self.assertIn("At a glance", out["reply"])

    def test_questions_before_any_search(self):
        out, _ = run({}, "How much is the second one?")
        self.assertEqual(out["reply"], replies.which_car("en", "no_results"))
        out, _ = run({}, "Compare the first two")
        self.assertEqual(out["reply"], replies.clarify("en"))


class TestSmallReplies(unittest.TestCase):

    def test_hello(self):
        out, fakes = run({}, "hi")
        self.assertEqual(out["reply"], replies.smalltalk("en"))
        self.assertEqual(
            (fakes.llm_calls, fakes.extract_calls, out["meta"]["llm_calls"]),
            (0, 0, 0),
        )
        self.assertEqual(out["state"], {"requirements": {}, "last_results": []})

    def test_no_usable_information_asks_one_friendly_question(self):
        out, fakes = run({}, "Hi, can you help me choose a car?")
        self.assertEqual(out["reply"], replies.ask_more_info("en"))
        self.assertEqual(out["cars"], [])
        self.assertEqual(fakes.extract_calls, 1)

    def test_an_unsure_message_goes_to_the_llm_router(self):
        out, fakes = run({}, "ok")
        self.assertEqual(out["reply"], "What kind of car are you looking for?")
        self.assertTrue(out["meta"]["router_used_llm"])
        self.assertEqual(out["meta"]["llm_calls"], 1)

    def test_an_unsure_message_when_the_api_is_down_uses_the_rules(self):
        out, _ = run({}, "ok", llm_down=True)
        self.assertEqual(out["reply"], replies.clarify("en"))

    def test_an_empty_message(self):
        out, fakes = run({}, "   ")
        self.assertEqual(out["reply"], replies.clarify("en"))
        self.assertEqual(fakes.llm_calls, 0)


class TestEdgeCases(unittest.TestCase):

    def test_a_budget_nothing_matches(self):
        out, _ = run({}, "I need a car under 200k")
        self.assertIn("couldn't find", out["reply"])
        self.assertIn("200,000", out["reply"])
        self.assertEqual(out["cars"], [])
        self.assertEqual(out["state"]["last_results"], [])
        self.assertEqual(out["state"]["requirements"]["max_price"], 200_000)
        self.assertEqual(out["meta"]["llm_calls"], 1)  # the extractor only

    def test_a_brand_and_body_type_with_no_match(self):
        out, _ = run({}, "I want a BMW pickup")
        self.assertIn("couldn't find", out["reply"])
        self.assertEqual(out["cars"], [])

    def test_the_connection_dropping_never_crashes(self):
        for error_kw in ({"extract_error": ConnectionError("ssl")},):
            out, _ = run({}, "I need a family car", **error_kw)
            self.assertEqual(out["reply"], replies.connection_error("en"))
            self.assertEqual(
                out["state"], {"requirements": {}, "last_results": []}
            )
            self.assertIn("ConnectionError", out["meta"]["error"])
        state = searched()
        out, _ = run(
            state, "make it cheaper", update_error=ConnectionError("ssl")
        )
        self.assertEqual(out["reply"], replies.connection_error("en"))
        self.assertEqual(out["state"], state)
        out, _ = run(
            {}, "أنا محتاج عربية عائلية", extract_error=ConnectionError("ssl")
        )
        self.assertEqual(out["reply"], replies.connection_error("ar"))

    def test_an_unexpected_error_is_reported_not_raised(self):
        with mock.patch(
            "app.recommendation.recommender.recommend",
            side_effect=RuntimeError("boom"),
        ):
            out, _ = run(
                {}, "I need a family car under 1.5 million with 5 seats"
            )
        self.assertEqual(out["reply"], replies.connection_error("en"))
        self.assertIn("RuntimeError", out["meta"]["error"])

    def test_the_api_down_still_gives_a_complete_recommendation(self):
        out, fakes = run(
            {},
            "I need a family car under 1.5 million with 5 seats",
            llm_down=True,
        )
        self.assertEqual(len(out["cars"]), 5)
        self.assertIn("At a glance", out["reply"])
        self.assertNotIn("Option 1", out["reply"])


class TestConversations(unittest.TestCase):
    """The multi-turn scripts of the handoff, in English and Arabic."""

    def play(self, messages, expected_actions):
        state, fakes = {}, Fakes()
        for message, action in zip(messages, expected_actions):
            before = fakes.llm_calls + fakes.extract_calls + fakes.update_calls
            out = respond(
                state,
                message,
                llm=fakes.llm,
                extract=fakes.extract,
                update=fakes.update,
            )
            self.assertEqual(out["meta"]["action"], action, message)
            self.assertIsNone(out["meta"]["error"], message)
            self.assertTrue(out["reply"].strip())
            self.assertEqual(
                detect_language(out["reply"]), detect_language(message), message
            )
            self.assertLessEqual(
                fakes.llm_calls
                + fakes.extract_calls
                + fakes.update_calls
                - before,
                2,
                message,
            )
            state = out["state"]
        return state

    def test_english(self):
        state = self.play(
            [
                "I need a family car under 1.5 million with 5 seats",
                "make it cheaper",
                "How much is the second one?",
                "Which one is the cheapest?",
                "Compare the first two",
            ],
            ["search", "refine", "question", "question", "compare"],
        )
        self.assertEqual(state["requirements"]["max_price"], 1_300_000)
        self.assertEqual(len(state["last_results"]), 5)

    def test_arabic(self):
        state = self.play(
            [
                "عايز عربية عائلية تحت مليون ونص",
                "خليها أرخص",
                "سعر التانية كام؟",
                "قارن أول عربيتين",
            ],
            ["search", "refine", "question", "compare"],
        )
        self.assertEqual(state["requirements"]["max_price"], 1_300_000)

    def test_the_second_one_refers_to_the_latest_search(self):
        fakes = Fakes()
        first = respond(
            {},
            "I need a family car under 1.5 million with 5 seats",
            llm=fakes.llm,
            extract=fakes.extract,
            update=fakes.update,
        )
        second = respond(
            first["state"],
            "make it cheaper",
            llm=fakes.llm,
            extract=fakes.extract,
            update=fakes.update,
        )
        answer = respond(
            second["state"],
            "How much is the second one?",
            llm=fakes.llm,
            extract=fakes.extract,
            update=fakes.update,
        )
        from app.catalog.retrieval import get_rows

        price = get_rows([second["state"]["last_results"][1]])[0]["price_egp"]
        self.assertIn(f"{price:,} EGP", answer["reply"])


class TestRateLimiter(unittest.TestCase):

    def limiter(self, max_calls=3):
        self.now, self.sleeps = [0.0], []

        def sleep(seconds):
            self.sleeps.append(seconds)
            self.now[0] += seconds

        return RateLimiter(
            max_calls=max_calls,
            window=60.0,
            clock=lambda: self.now[0],
            sleep=sleep,
        )

    def test_calls_under_the_limit_never_wait(self):
        limiter = self.limiter()
        for _ in range(3):
            limiter.wait()
        self.assertEqual(self.sleeps, [])

    def test_the_call_over_the_limit_waits_until_the_oldest_one_expires(self):
        limiter = self.limiter()
        for t in (0, 10, 20):
            self.now[0] = t
            limiter.wait()
        self.now[0] = 30
        limiter.wait()  # 4th call inside 60 s
        self.assertEqual(len(self.sleeps), 1)
        self.assertAlmostEqual(self.sleeps[0], 30.1, places=3)  # until t = 60.1

    def test_old_calls_expire(self):
        limiter = self.limiter()
        for t in (0, 1, 2):
            self.now[0] = t
            limiter.wait()
        self.now[0] = 100
        limiter.wait()
        self.assertEqual(self.sleeps, [])

    def test_safe_call_llm_asks_the_limiter_before_every_attempt(self):
        good = mock.Mock(text="ok")
        with mock.patch.object(
            safe_call, "LIMITER"
        ) as limiter, mock.patch.object(
            safe_call.time, "sleep"
        ), mock.patch.object(
            safe_call.gemini_client,
            "call_llm",
            side_effect=[ConnectionError("x"), good],
        ):
            self.assertEqual(safe_call.safe_call_llm("p"), "ok")
        self.assertEqual(limiter.wait.call_count, 2)


if __name__ == "__main__":
    unittest.main()
