"""
Tests for the non-search answers: factual questions about one car (LLM text + checks + fallback),
questions about the shown cars as a group, comparison, and the small fixed replies.
No API calls: the LLM is replaced by a fake. Run from the project root:
    python -m unittest tests.test_answer -v
"""

import json
import re
import unittest

import pandas as pd

from app import config

from app.answering import replies
from app.answering.answer import answer_question, compare_reply
from app.answering.facts import build_facts
from app.answering.grounding import detect_language
from app.recommendation.recommender import recommend
from app.answering.render import render_reply

DF = pd.read_csv(config.CLEAN_CARS_CSV)
SHOWN = [28, 35, 282]  # Tucson, Ioniq 5 (EV), Tucson
STATE = {
    "requirements": {"max_price": 1_500_000, "usage": ["family"]},
    "last_results": SHOWN,
}
EMPTY = {}
OFFER_EN = (
    "Would you like me to compare it with another car, or find similar ones?"
)
OFFER_AR = "تحب أقارنها بعربية تانية أو أدور على عربيات شبهها؟"
_UNSET = object()


class FakeLLM:
    def __init__(self, reply=None, answerable=True, raw=_UNSET):
        self.reply, self.answerable, self.raw, self.prompts = (
            reply,
            answerable,
            raw,
            [],
        )

    def __call__(self, prompt):
        self.prompts.append(prompt)
        if self.raw is not _UNSET:
            return self.raw
        return json.dumps(
            {"answerable": self.answerable, "reply": self.reply},
            ensure_ascii=False,
        )


def ask(message, state=STATE, llm=None, language=None):
    llm = llm or FakeLLM(
        raw=None
    )  # default: API unreachable -> Python fallback
    language = language or detect_language(message)
    return answer_question(message, state, language, llm=llm), llm


class TestFactualQuestionWithLLM(unittest.TestCase):

    def test_a_grounded_answer_is_used_and_a_next_step_is_offered(self):
        llm = FakeLLM(
            "The Hyundai Tucson has a 539 L trunk, and it is the same in every version."
        )
        out, _ = ask("What is the trunk size of the Tucson?", EMPTY, llm)
        self.assertEqual(out["source"], "llm")
        self.assertEqual(out["llm_calls"], 1)
        self.assertTrue(
            out["reply"].startswith("The Hyundai Tucson has a 539 L trunk")
        )
        self.assertTrue(out["reply"].endswith(OFFER_EN))
        self.assertEqual(len(llm.prompts), 1)

    def test_arabic_answer_gets_the_arabic_offer(self):
        llm = FakeLLM("سعة شنطة التوسان 539 لتر في كل الفئات.")
        out, _ = ask("سعة شنطة التوسان كام؟", EMPTY, llm)
        self.assertEqual(out["source"], "llm")
        self.assertTrue(out["reply"].endswith(OFFER_AR))

    def test_the_prompt_has_the_facts_and_the_question_only(self):
        llm = FakeLLM("The Hyundai Tucson has a 539 L trunk.")
        ask("What is the trunk size of the Tucson?", EMPTY, llm)
        prompt = llm.prompts[0]
        self.assertIn("What is the trunk size of the Tucson?", prompt)
        self.assertIn("539", prompt)
        self.assertNotIn("car_id", prompt)
        self.assertIn("answerable", prompt)
        self.assertNotIn("Sportage", prompt)

    def test_the_prompt_separates_what_is_the_same_from_what_differs(self):
        llm = FakeLLM("x", answerable=False)
        ask("How many airbags does the Corolla have?", EMPTY, llm)
        prompt = llm.prompts[0]
        self.assertIn('"differs_by_version"', prompt)
        self.assertRegex(
            prompt, r'"version": "[^"]+ \d{4} (New|Used)", [^}]*"airbags": 4'
        )
        llm = FakeLLM("x", answerable=False)
        ask("What is the trunk size of the Tucson?", EMPTY, llm)
        same = llm.prompts[0].split('"same_in_all_versions": ')[1].split("}")[0]
        self.assertIn('"trunk_capacity_l": 539', same)
        self.assertNotIn("price_egp", same)

    def test_a_number_that_is_not_in_the_data_is_replaced_by_the_python_answer(
        self,
    ):
        out, _ = ask(
            "What is the trunk size of the Tucson?",
            EMPTY,
            FakeLLM("The Tucson trunk is 600 L."),
        )
        self.assertEqual(out["source"], "fallback")
        self.assertEqual(out["reason"], "failed_check")
        self.assertIn("539 L", out["reply"])
        self.assertNotIn("600", out["reply"])

    def test_unsupported_claims_are_replaced(self):
        out, _ = ask(
            "What is the trunk size of the Tucson?",
            EMPTY,
            FakeLLM("It has 539 L and it is very reliable."),
        )
        self.assertEqual(out["source"], "fallback")

    def test_another_car_in_the_answer_is_replaced(self):
        out, _ = ask(
            "What is the trunk size of the Tucson?",
            EMPTY,
            FakeLLM("539 L, more than the Sportage."),
        )
        self.assertEqual(out["source"], "fallback")

    def test_wrong_language_is_replaced(self):
        out, _ = ask(
            "سعة شنطة التوسان كام؟", EMPTY, FakeLLM("The trunk is 539 L.")
        )
        self.assertEqual(out["source"], "fallback")
        self.assertEqual(out["reason"], "wrong_language")

    def test_api_down_or_bad_answer_gives_the_python_answer(self):
        for raw, reason in [
            (None, "llm_unreachable"),
            ("not json", "bad_json"),
            (json.dumps({"reply": ""}), "bad_json"),
        ]:
            with self.subTest(raw=raw):
                out, _ = ask(
                    "What is the trunk size of the Tucson?",
                    EMPTY,
                    FakeLLM(raw=raw),
                )
                self.assertEqual(
                    (out["source"], out["reason"]), ("fallback", reason)
                )
                self.assertIn("539 L", out["reply"])
                self.assertTrue(out["reply"].endswith(OFFER_EN))

    def test_not_answerable_gets_the_fixed_message_not_free_text(self):
        # no known field in the question, so Gemini's "not answerable" is believed
        llm = FakeLLM("It is perfect for long trips.", answerable=False)
        out, _ = ask("Is the Tucson good for long trips?", EMPTY, llm)
        self.assertEqual(
            (out["source"], out["reason"], out["llm_calls"]),
            ("template", "not_in_data", 1),
        )
        self.assertIn("I don't have that information", out["reply"])
        self.assertNotIn("perfect", out["reply"])

    def test_topics_the_data_cannot_cover_are_refused_in_python_without_the_llm(
        self,
    ):
        # "cost" must NOT be read as the price here
        for question in [
            "How much does maintenance cost for the Tucson?",
            "What is the resale value of the Tucson?",
            "Does the Tucson have a warranty?",
            "What colors does the Tucson come in?",
            "صيانة التوسان بتكلف كام؟",
            "عليها ضمان التوسان؟",
        ]:
            with self.subTest(question=question):
                llm = FakeLLM("539 L")
                out, _ = ask(question, EMPTY, llm)
                self.assertEqual(llm.prompts, [])
                self.assertEqual(
                    (out["source"], out["reason"], out["llm_calls"]),
                    ("template", "not_in_data", 0),
                )
                self.assertNotIn("EGP", out["reply"])
                self.assertNotIn("جنيه", out["reply"])

    def test_gemini_refusing_a_question_the_data_can_answer_is_not_believed(
        self,
    ):
        # the real bug: "How much is the second one?" got "I don't have that information"
        llm = FakeLLM("", answerable=False)
        out, _ = ask("How much is the second one?", STATE, llm)
        price = int(DF[DF.car_id == 35].price_egp.iloc[0])
        self.assertEqual(
            (out["source"], out["reason"]), ("fallback", "llm_refused")
        )
        self.assertIn(f"{price:,} EGP", out["reply"])
        self.assertIn("Ioniq 5", out["reply"])

    def test_the_prompt_says_that_the_cars_in_the_facts_are_the_ones_meant(
        self,
    ):
        llm = FakeLLM("x", answerable=False)
        ask("How much is the second one?", STATE, llm)
        prompt = llm.prompts[0].lower()
        self.assertIn(
            "the cars in the facts are the ones the user means", prompt
        )
        self.assertIn(
            '("the second one", "the first one")', prompt
        )  # the hint, not just the question

    def test_values_that_differ_between_versions_are_not_forced_into_one_number(
        self,
    ):
        out, _ = ask(
            "How many airbags does the Corolla have?", EMPTY, FakeLLM(raw=None)
        )
        self.assertIn("4", out["reply"])
        self.assertIn("7", out["reply"])
        self.assertRegex(out["reply"], r"(?i)version")
        bad, _ = ask(
            "How many airbags does the Corolla have?",
            EMPTY,
            FakeLLM("The Corolla has 5 airbags."),
        )
        self.assertEqual(bad["source"], "fallback")


class TestOnlyTheAskedNumbersAreAllowed(unittest.TestCase):

    def test_a_number_of_another_field_is_rejected(self):
        # asked about the trunk: the seat count (7) must not slip in
        rows = DF[DF.model == "Xpander"]
        trunk, seats = int(rows.trunk_capacity_l.iloc[0]), int(
            rows.seats.iloc[0]
        )
        self.assertNotIn(seats, {len(rows), 1})
        out, _ = ask(
            "What is the trunk size of the Xpander?",
            EMPTY,
            FakeLLM(
                f"The Mitsubishi Xpander has a {trunk} L trunk and {seats} seats."
            ),
        )
        self.assertEqual(
            (out["source"], out["reason"]), ("fallback", "failed_check")
        )
        out, _ = ask(
            "What is the trunk size of the Xpander?",
            EMPTY,
            FakeLLM(f"The Mitsubishi Xpander has a {trunk} L trunk."),
        )
        self.assertEqual(out["source"], "llm")

    def test_model_years_may_be_used_to_name_a_version(self):
        year = int(DF[DF.model == "Corolla"].year.iloc[0])
        out, _ = ask(
            "How many airbags does the Corolla have?",
            EMPTY,
            FakeLLM(
                f"The {year} Toyota Corolla has 4 airbags, and other versions have more."
            ),
        )
        self.assertEqual(out["source"], "llm", out)


class TestWhichCar(unittest.TestCase):

    def test_brand_only_asks_which_model_without_the_llm(self):
        llm = FakeLLM("unused")
        out, _ = ask("How much is a Toyota?", EMPTY, llm)
        self.assertEqual(llm.prompts, [])
        self.assertEqual((out["source"], out["llm_calls"]), ("template", 0))
        self.assertIn("Toyota", out["reply"])
        self.assertTrue(
            any(
                m in out["reply"]
                for m in DF[DF.brand == "Toyota"].model.unique()
            )
        )

    def test_unknown_car(self):
        out, llm = ask("What is the weather today?", EMPTY)
        self.assertEqual(llm.prompts, [])
        self.assertEqual(out["reason"], "not_found")

    def test_ordinal_without_shown_cars(self):
        out, _ = ask("Is the first one automatic?", EMPTY)
        self.assertEqual(out["reason"], "no_results")

    def test_ordinal_out_of_range(self):
        out, _ = ask("Tell me about the third one", {"last_results": [28, 35]})
        self.assertEqual(out["reason"], "out_of_range")

    def test_every_message_exists_in_both_languages(self):
        for language in ("en", "ar"):
            for text in [
                replies.ask_more_info(language),
                replies.clarify(language),
                replies.smalltalk(language),
                replies.connection_error(language),
                replies.nothing_changed(language),
                replies.not_in_data(language),
                replies.which_car(language, "not_found"),
                replies.which_car(language, "no_results"),
                replies.which_car(language, "out_of_range", shown=2),
                replies.which_car(
                    language, "brand_only", brand="Toyota", models=["Corolla"]
                ),
            ]:
                self.assertTrue(text.strip())
                self.assertEqual(detect_language(text), language, text)


class TestShownCar(unittest.TestCase):

    def test_ordinal_questions_use_the_car_that_was_shown(self):
        llm = FakeLLM("It costs 3,000,000 EGP.")
        out, _ = ask(
            "How much is the second one?", STATE, llm
        )  # car 35 = Hyundai Ioniq 5
        self.assertIn("Ioniq 5", llm.prompts[0])
        self.assertEqual(
            out["source"], "fallback"
        )  # 3,000,000 is not its price
        price = int(DF[DF.car_id == 35].price_egp.iloc[0])
        self.assertIn(f"{price:,} EGP", out["reply"])

    def test_the_ev_answer_uses_kwh(self):
        out, _ = ask("What is the fuel consumption of the second one?", STATE)
        self.assertIn("kWh/100km", out["reply"])
        out, _ = ask("What is the fuel consumption of the first one?", STATE)
        self.assertIn("L/100km", out["reply"])


class TestGroupQuestions(unittest.TestCase):
    """'Which one is the cheapest?' about the shown cars: Python computes it, no LLM."""

    def shown_rows(self):
        return DF[DF.car_id.isin(SHOWN)].set_index("car_id").loc[SHOWN]

    def test_cheapest(self):
        rows = self.shown_rows()
        cheapest = int(rows.price_egp.min())
        position = list(rows.price_egp).index(cheapest) + 1
        for message in ["Which one is the cheapest?", "أنهي واحدة أرخص؟"]:
            with self.subTest(message=message):
                out, llm = ask(message, STATE)
                self.assertEqual(
                    (out["source"], out["llm_calls"]), ("template", 0)
                )
                self.assertEqual(llm.prompts, [])
                self.assertIn(f"{cheapest:,}", out["reply"])
                self.assertRegex(out["reply"], rf"\b{position}\b")

    def test_biggest_trunk_and_newest(self):
        rows = self.shown_rows()
        out, _ = ask("Which one has the biggest trunk?", STATE)
        self.assertIn(f"{int(rows.trunk_capacity_l.max())} L", out["reply"])
        out, _ = ask("Which one is the newest?", STATE)
        self.assertIn(str(int(rows.year.max())), out["reply"])

    def test_most_economical_ignores_the_ev(self):
        # kWh and liters cannot be compared: the answer must be a petrol car
        rows = self.shown_rows()
        petrol = rows[~rows.is_ev]
        out, _ = ask("Which one is the most economical?", STATE)
        self.assertIn(
            f"{petrol.fuel_consumption.min():g} L/100km", out["reply"]
        )

    def test_without_shown_cars(self):
        out, _ = ask("Which one is the cheapest?", EMPTY)
        self.assertEqual(out["reason"], "no_results")


class TestCompare(unittest.TestCase):

    def test_the_first_two_side_by_side(self):
        out = compare_reply("Compare the first two", STATE, "en")
        self.assertEqual((out["source"], out["llm_calls"]), ("template", 0))
        names = [
            f"{r['brand']} {r['model']}"
            for r in DF[DF.car_id.isin(SHOWN[:2])]
            .set_index("car_id")
            .loc[SHOWN[:2]]
            .to_dict("records")
        ]
        for name in names:
            self.assertIn(name, out["reply"])
        self.assertIn("At a glance", out["reply"])
        self.assertEqual(out["car_ids"], SHOWN[:2])

    def test_original_positions_are_kept_for_cars_one_and_three(self):
        out = compare_reply("Compare the first and the third one", STATE, "en")
        self.assertEqual(out["car_ids"], [SHOWN[0], SHOWN[2]])
        self.assertRegex(out["reply"], r"(?m)^1\. ")
        self.assertRegex(out["reply"], r"(?m)^3\. ")
        self.assertNotRegex(out["reply"], r"(?m)^2\. ")

    def test_arabic(self):
        out = compare_reply("قارن أول عربيتين", STATE, "ar")
        self.assertIn("بنظرة سريعة", out["reply"])
        self.assertIn("جنيه", out["reply"])

    def test_over_budget_line_appears_only_for_a_car_over_the_budget(self):
        state = {
            "requirements": {"max_price": 1_500_000},
            "last_results": SHOWN,
        }
        over = recommend(
            {"max_price": 1_500_000, "min_seats": 5, "usage": ["family"]}
        )
        flagged = int(over[over.over_budget_pct > 0].car_id.iloc[0])
        inside = int(over[over.over_budget_pct == 0].car_id.iloc[0])
        state["last_results"] = [inside, flagged]
        out = compare_reply("Compare the first two", state, "en")
        self.assertEqual(out["reply"].count("Over budget"), 1)
        out = compare_reply("Compare the first two", STATE, "en")
        self.assertNotIn("Over budget", out["reply"])
        self.assertNotIn("10%", out["reply"])

    def test_fewer_than_two_cars(self):
        out = compare_reply(
            "Compare the first two", {"last_results": [28]}, "en"
        )
        self.assertEqual(out["reason"], "need_two_cars")


class TestQuestionSetFromTheCSV(unittest.TestCase):
    """The ~10 questions of the handoff, with answers checked against data/processed/cars_clean.csv.
    They run on the Python answer (API down), so they test the retrieval + the templates.
    """

    def low_high(self, model, col):
        v = DF[DF.model == model][col]
        return int(v.min()), int(v.max())

    def test_english_and_arabic_questions(self):
        lo, hi = self.low_high("Tucson", "price_egp")
        cases = [
            ("What is the trunk size of the Tucson?", ["539 L"]),
            ("How many seats does the Tucson have?", ["5 seats"]),
            ("What is the trunk capacity of the Sportage?", ["543 L"]),
            ("Is the Hilux a pickup?", ["Pickup"]),
            ("Is the Atto 3 electric?", ["Electric"]),
            ("How many seats does the Xpander have?", ["7 seats"]),
            ("How many airbags does the Corolla have?", ["4", "7", "version"]),
            ("What fuel does the Corolla use?", ["Hybrid", "Petrol"]),
            ("How much is the Tucson?", [f"{lo:,} EGP", f"{hi:,} EGP"]),
            ("سعة شنطة كورولا كروس كام؟", ["487 لتر"]),
            ("كام مقعد في الاكسباندر؟", ["7 مقاعد"]),
            ("سعر التوسان كام؟", [f"{lo:,} جنيه", f"{hi:,} جنيه"]),
        ]
        for question, expected in cases:
            with self.subTest(question=question):
                out, _ = ask(question, EMPTY)
                self.assertIn(out["source"], ("fallback",))
                for text in expected:
                    self.assertIn(text, out["reply"])


class TestNothingIsInvented(unittest.TestCase):
    def test_python_answers_only_contain_numbers_from_the_rows(self):
        from app.answering.grounding import find_numbers

        allowed = set()
        for col in [
            "price_egp",
            "trunk_capacity_l",
            "seats",
            "airbags",
            "horsepower",
            "year",
            "mileage_km",
            "engine_cc",
            "fuel_consumption",
        ]:
            allowed |= {float(x) for x in DF[col].dropna().unique()}
        allowed |= {float(i) for i in range(0, 12)}
        for question in [
            "What is the trunk size of the Tucson?",
            "How much is the Corolla?",
            "Tell me about the Hilux",
            "كام مقعد في الاكسباندر؟",
            "Which one is the cheapest?",
        ]:
            out, _ = ask(question, STATE)
            bad = [
                n["text"]
                for n in find_numbers(out["reply"])
                if n["value"] not in allowed
            ]
            self.assertEqual(bad, [], (question, out["reply"]))


if __name__ == "__main__":
    unittest.main()
