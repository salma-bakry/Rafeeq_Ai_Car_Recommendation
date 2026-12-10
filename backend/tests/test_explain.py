"""
Tests for 4c-4: explain_recommendations.
The LLM writes ONE short "why" text per car; Python checks each text on its own, keeps the good
ones and renders the whole reply (render.py). No API calls: the LLM is replaced by a fake.
Run from the project root:   python -m unittest tests.test_explain -v
"""

import json
import re
import unittest

from app.answering.explain import (
    build_prompt,
    explain_recommendations,
    parse_explanations,
)
from app.answering.facts import build_facts
from app.answering.grounding import check_against_facts, fallback_reply
from app.recommendation.recommender import recommend
from app.answering.render import render_reply

REQ_OVER = {
    "max_price": 1_500_000,
    "min_seats": 5,
    "usage": ["family"],
}  # car 4 is +0.3% over
REQ_NONE = {"max_price": 3_000_000, "usage": ["family"]}  # nothing over budget
REQ_USED = {"max_price": 600_000, "condition": "Used", "usage": ["budget"]}
REQ_EV = {"max_price": 2_000_000, "usage": ["performance"]}
REQ_NO_MATCH = {"max_price": 200_000}
# internal names written with underscores; plain words like "newest" are fine and appear on purpose
HIGHLIGHT_KEYS = [
    "lowest_price",
    "largest_trunk",
    "most_airbags",
    "most_powerful",
    "most_seats",
    "lowest_fuel_consumption",
    "lowest_mileage",
    "highest_price",
    "smallest_trunk",
    "fewest_airbags",
    "least_powerful",
    "fewest_seats",
    "highest_fuel_consumption",
    "highest_mileage",
]


def facts_for(req):
    return build_facts(req, recommend(req))


def good_whys(facts, language="en"):
    """One distinct, grounded text per car, using only that car's own numbers."""
    whys = {}
    for c in facts["cars"]:
        if language == "ar":
            text = (
                f"الاختيار رقم {c['position']} مناسب لأن فيها {c['seats']} مقاعد وشنطة "
                f"{c['trunk_capacity_l']} لتر، فهي عملية للعيلة."
            )
            if "over_budget_pct" in c:
                text += (
                    f" عيبها إنها أعلى من الميزانية بنسبة {c['over_budget_pct']:g}%، "
                    f"وبقبل لحد {facts['budget_note']['flex_percent']}% فوق الميزانية."
                )
        else:
            text = (
                f"Option {c['position']} suits you because it has {c['seats']} seats and a "
                f"{c['trunk_capacity_l']} L trunk, which is practical for a family."
            )
            if "over_budget_pct" in c:
                text += (
                    f" The trade-off is that it is {c['over_budget_pct']:g}% over your budget, "
                    f"and I accept up to {facts['budget_note']['flex_percent']}% above it."
                )
        whys[c["position"]] = text
    return whys


_UNSET = object()


class FakeLLM:
    """Answers with {"cars": [{"position", "why"}...]} (or `raw` as is, even None); counts calls."""

    def __init__(self, whys=None, raw=_UNSET):
        self.whys, self.raw, self.prompts = whys, raw, []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        if self.raw is not _UNSET:
            return self.raw
        cars = [{"position": p, "why": w} for p, w in self.whys.items()]
        return json.dumps({"cars": cars}, ensure_ascii=False)


def run(req, whys=None, language="en", **fake_kw):
    results = recommend(req)
    llm = FakeLLM(whys, **fake_kw)
    return (
        explain_recommendations(req, results, language, llm=llm),
        build_facts(req, results),
        llm,
    )


class TestHappyPath(unittest.TestCase):

    def test_good_texts_are_kept_and_cost_one_call(self):
        for req, language in [
            (REQ_OVER, "en"),
            (REQ_NONE, "en"),
            (REQ_USED, "en"),
            (REQ_EV, "en"),
            (REQ_OVER, "ar"),
            (REQ_NONE, "ar"),
        ]:
            with self.subTest(req=req, language=language):
                facts = facts_for(req)
                whys = good_whys(facts, language)
                out, facts, llm = run(req, whys, language)
                self.assertEqual(out["source"], "llm", out)
                self.assertEqual(out["dropped"], {})
                self.assertEqual(out["llm_calls"], 1)
                self.assertEqual(len(llm.prompts), 1)
                self.assertEqual(
                    out["reply"], render_reply(facts, whys, language)
                )
                self.assertTrue(check_against_facts(out["reply"], facts)["ok"])

    def test_the_helper_texts_really_pass_the_per_car_check(self):
        # guards the tests themselves
        from app.answering.grounding import check_car_text

        for req in (REQ_OVER, REQ_NONE, REQ_USED, REQ_EV):
            for language in ("en", "ar"):
                facts = facts_for(req)
                for c in facts["cars"]:
                    r = check_car_text(
                        good_whys(facts, language)[c["position"]],
                        c,
                        facts,
                        language,
                    )
                    self.assertTrue(r["ok"], (req, language, c["position"], r))


class TestNoCars(unittest.TestCase):

    def test_no_match_never_calls_the_llm(self):
        for language in ("en", "ar"):
            out, facts, llm = run(REQ_NO_MATCH, {1: "unused"}, language)
            self.assertEqual(llm.prompts, [])
            self.assertEqual(
                (out["source"], out["reason"], out["llm_calls"]),
                ("fallback", "no_cars", 0),
            )
            self.assertIn("200,000", out["reply"])


class TestOneBadTextDoesNotSpoilTheRest(unittest.TestCase):

    def partial(self, bad_position, bad_text, req=REQ_NONE, language="en"):
        facts = facts_for(req)
        whys = good_whys(facts, language)
        whys[bad_position] = bad_text
        out, facts, _ = run(req, whys, language)
        self.assertEqual(out["source"], "partial", out)
        self.assertEqual(list(out["dropped"]), [bad_position])
        self.assertNotIn(bad_text, out["reply"])
        for p in whys:
            if p != bad_position:
                self.assertIn(whys[p], out["reply"])
        self.assertTrue(check_against_facts(out["reply"], facts)["ok"])
        return out, facts

    def test_a_real_number_from_another_car(self):
        facts = facts_for(REQ_NONE)
        other_price = facts["cars"][1]["price_egp"]
        out, _ = self.partial(1, f"Option 1 costs {other_price:,} EGP.")
        self.assertEqual(out["dropped"][1]["reason"], "failed_check")

    def test_another_car_mentioned(self):
        facts = facts_for(REQ_NONE)
        names = [c["name"].split()[1] for c in facts["cars"]]
        other = next(n for n in names if n != names[0])
        out, _ = self.partial(1, f"Option 1 is better than the {other}.")
        self.assertEqual(out["dropped"][1]["reason"], "failed_check")
        self.assertTrue(out["dropped"][1]["problems"]["unknown_cars"])

    def test_internal_names_leaking(self):
        out, _ = self.partial(2, "Option 2 is the lowest_price choice.")
        self.assertTrue(out["dropped"][2]["problems"]["leaked_keys"])

    def test_unsupported_claim(self):
        out, _ = self.partial(
            3, "Option 3 is very reliable and cheap to maintain."
        )
        self.assertTrue(out["dropped"][3]["problems"]["unsupported_claims"])

    def test_the_ten_percent_for_a_car_that_is_not_over_budget(self):
        out, _ = self.partial(
            1,
            "Option 1 is fine, and I accept up to 10% above your budget.",
            req=REQ_OVER,
        )
        self.assertIn("10", out["dropped"][1]["problems"]["bad_numbers"])

    def test_english_words_in_an_arabic_text(self):
        out, _ = self.partial(
            2, "الاختيار رقم 2 تعتبر newest وفيها airbags", language="ar"
        )
        self.assertTrue(out["dropped"][2]["problems"]["foreign_words"])

    def test_wrong_language(self):
        out, _ = self.partial(
            2, "Option 2 is a practical family car.", language="ar"
        )
        self.assertEqual(out["dropped"][2]["reason"], "wrong_language")
        out, _ = self.partial(
            2, "الاختيار رقم 2 عملي جدا للعيلة", language="en"
        )
        self.assertEqual(out["dropped"][2]["reason"], "wrong_language")

    def test_too_long(self):
        out, _ = self.partial(2, "Option 2 is practical. " * 40)
        self.assertEqual(out["dropped"][2]["reason"], "too_long")

    def test_empty_text(self):
        out, _ = self.partial(2, "   ")
        self.assertEqual(out["dropped"][2]["reason"], "empty")

    def test_a_missing_entry(self):
        facts = facts_for(REQ_NONE)
        whys = good_whys(facts)
        del whys[3]
        out, _, _ = run(REQ_NONE, whys)
        self.assertEqual(out["source"], "partial")
        self.assertEqual(
            out["dropped"], {3: {"reason": "missing", "problems": None}}
        )

    def test_an_exact_duplicate_text_is_dropped(self):
        facts = facts_for(REQ_NONE)
        whys = {
            c["position"]: "A practical family choice." for c in facts["cars"]
        }
        out, _, _ = run(REQ_NONE, whys)
        self.assertEqual(out["source"], "partial")
        self.assertEqual(list(out["dropped"]), [2, 3, 4, 5])
        self.assertTrue(
            all(d["reason"] == "duplicate" for d in out["dropped"].values())
        )


class TestEverythingFails(unittest.TestCase):

    def check_fallback(self, out, facts, reason, language="en"):
        self.assertEqual(out["source"], "fallback")
        self.assertEqual(out["reason"], reason)
        self.assertEqual(out["reply"], fallback_reply(facts, language))
        self.assertTrue(check_against_facts(out["reply"], facts)["ok"])
        self.assertEqual(
            out["llm_calls"], 1
        )  # the fallback costs no extra call

    def test_api_unreachable(self):
        out, facts, _ = run(REQ_OVER, raw=None)
        self.check_fallback(out, facts, "llm_unreachable")

    def test_not_json_or_wrong_shape(self):
        for raw in [
            "Sure! Here are some cars",
            "[1, 2]",
            json.dumps({"reply": "x"}),
            json.dumps({"cars": "x"}),
            json.dumps({"cars": []}) + " trailing",
        ]:
            with self.subTest(raw=raw):
                out, facts, _ = run(REQ_OVER, raw=raw)
                self.check_fallback(out, facts, "bad_json")

    def test_every_text_dropped(self):
        facts = facts_for(REQ_NONE)
        whys = {c["position"]: "It is very reliable." for c in facts["cars"]}
        out, facts, _ = run(REQ_NONE, whys)
        self.check_fallback(out, facts, "all_dropped")
        self.assertEqual(len(out["dropped"]), 5)

    def test_json_inside_code_fences_is_accepted(self):
        facts = facts_for(REQ_OVER)
        raw = (
            "```json\n"
            + json.dumps(
                {
                    "cars": [
                        {"position": p, "why": w}
                        for p, w in good_whys(facts).items()
                    ]
                }
            )
            + "\n```"
        )
        out, _, _ = run(REQ_OVER, raw=raw)
        self.assertEqual(out["source"], "llm")


class TestParser(unittest.TestCase):
    """Gemini does not always return exactly the shape we asked for. Accept what is clearly usable."""

    def test_the_normal_shape(self):
        raw = json.dumps(
            {
                "cars": [
                    {"position": 1, "why": "A."},
                    {"position": 2, "why": "B."},
                ]
            }
        )
        self.assertEqual(parse_explanations(raw), {1: "A.", 2: "B."})

    def test_positions_written_as_text(self):
        raw = json.dumps(
            {
                "cars": [
                    {"position": "1", "why": "A."},
                    {"position": "2", "why": "B."},
                ]
            }
        )
        self.assertEqual(parse_explanations(raw), {1: "A.", 2: "B."})

    def test_a_bare_list(self):
        raw = json.dumps(
            [{"position": 1, "why": "A."}, {"position": 2, "why": "B."}]
        )
        self.assertEqual(parse_explanations(raw), {1: "A.", 2: "B."})

    def test_another_name_for_the_text(self):
        raw = json.dumps(
            {
                "cars": [
                    {"position": 1, "text": "A."},
                    {"position": 2, "explanation": "B."},
                ]
            }
        )
        self.assertEqual(parse_explanations(raw), {1: "A.", 2: "B."})

    def test_text_around_the_json(self):
        raw = 'Sure! Here you go:\n{"cars": [{"position": 1, "why": "A."}]}\nHope it helps.'
        self.assertEqual(parse_explanations(raw), {1: "A."})

    def test_a_truncated_answer_keeps_the_complete_entries(self):
        raw = '{"cars": [{"position": 1, "why": "Good."}, {"position": 2, "why": "Also goo'
        self.assertEqual(parse_explanations(raw), {1: "Good."})

    def test_quotes_and_arabic_survive(self):
        raw = '{"cars": [{"position": 1, "why": "He said \\"hi\\" و عربي"}'  # broken JSON on purpose
        self.assertEqual(parse_explanations(raw), {1: 'He said "hi" و عربي'})

    def test_unusable_answers(self):
        for raw in [
            None,
            "",
            "Sure! Here are some cars",
            "[1, 2]",
            json.dumps({"reply": "x"}),
            json.dumps({"cars": "x"}),
            json.dumps({"cars": []}) + " trailing",
            "{}",
        ]:
            with self.subTest(raw=raw):
                self.assertIsNone(parse_explanations(raw))

    def test_a_tolerated_shape_still_gives_a_normal_result(self):
        facts = facts_for(REQ_NONE)
        raw = json.dumps(
            {
                "cars": [
                    {"position": str(p), "why": w}
                    for p, w in good_whys(facts).items()
                ]
            }
        )
        out, _, _ = run(REQ_NONE, raw=raw)
        self.assertEqual(out["source"], "llm")

    def test_a_bad_answer_keeps_a_preview_for_debugging(self):
        raw = "Sorry, I cannot do that. " * 30
        out, _, _ = run(REQ_NONE, raw=raw)
        self.assertEqual(out["reason"], "bad_json")
        self.assertTrue(
            out["raw_preview"].startswith("Sorry, I cannot do that.")
        )
        self.assertLessEqual(len(out["raw_preview"]), 300)


class TestPrompt(unittest.TestCase):

    def test_contains_the_facts_and_the_key_instructions(self):
        facts = facts_for(REQ_OVER)
        prompt = build_prompt(facts, "en")
        for c in facts["cars"]:
            self.assertIn(c["name"], prompt)
        for phrase in [
            "ONLY the FACTS",
            "2 to 3 sentences",
            "English",
            "different texts",
            "already shown",
            "never mention another car",
        ]:
            self.assertIn(phrase.lower(), prompt.lower(), phrase)

    def test_arabic_prompt_asks_for_arabic_without_english_words(self):
        prompt = build_prompt(facts_for(REQ_NONE), "ar")
        self.assertIn("Arabic", prompt)
        self.assertIn("English words", prompt)

    def test_the_internal_highlight_names_never_reach_the_llm(self):
        for req in (REQ_OVER, REQ_NONE, REQ_USED, REQ_EV):
            prompt = build_prompt(facts_for(req), "en")
            for key in HIGHLIGHT_KEYS + ["highlights", "lowlights"]:
                self.assertNotIn(key, prompt, key)
            facts_part = prompt.split(
                "FACTS (the only information you may use):"
            )[1].split("WHAT TO WRITE")[0]
            # the only snake_case words the LLM may see are the data field names of the facts
            allowed_fields = {
                "price_egp",
                "trunk_capacity_l",
                "fuel_consumption_unit",
                "engine_cc",
                "mileage_km",
                "fuel_consumption",
                "over_budget_pct",
                "flex_percent",
                "max_price",
                "min_seats",
                "body_type",
                "fuel_type",
                "cars_found",
                "what_matters_to_the_user",
                "trade_offs",
                "budget_note",
                "positions_over_budget",
                "min_price",
            }
            found = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", facts_part))
            self.assertEqual(found - allowed_fields, set())

    def test_strengths_and_trade_offs_are_in_plain_words(self):
        prompt = build_prompt(facts_for(REQ_NONE), "en")
        self.assertIn('"strengths"', prompt)
        self.assertIn('"trade_offs"', prompt)
        self.assertRegex(prompt, r"of these cars")

    def test_what_matters_to_the_user_follows_their_usage(self):
        family = build_prompt(facts_for(REQ_NONE), "en")
        self.assertIn("what_matters_to_the_user", family)
        part = family.split("what_matters_to_the_user")[1].split("]")[0]
        for word in ["seats", "trunk", "airbags", "staying within the budget"]:
            self.assertIn(word, part)
        budget = build_prompt(facts_for(REQ_USED), "en")
        self.assertIn(
            "low price",
            budget.split("what_matters_to_the_user")[1].split("]")[0],
        )

    def test_nothing_is_invented_about_what_the_user_wants(self):
        # {"brand": "BMW"} has no usage: the recommender's DEFAULT usage must NOT be sent as a wish
        prompt = build_prompt(facts_for({"brand": "BMW"}), "en")
        self.assertIn('"what_matters_to_the_user": []', prompt)
        self.assertNotIn(
            "low fuel consumption", prompt.split("WHAT TO WRITE")[0]
        )
        self.assertIn("empty", prompt.lower())

    def test_budget_numbers_and_flexibility_never_reach_the_llm(self):
        # Python writes the over-budget line; the LLM only gets a plain-words status per car
        for req in (REQ_OVER, REQ_NONE, REQ_USED):
            prompt = build_prompt(facts_for(req), "en")
            for word in [
                "flex_percent",
                "over_budget_pct",
                "budget_note",
                "positions_over_budget",
            ]:
                self.assertNotIn(word, prompt, (req, word))

    def test_each_car_gets_a_plain_budget_status(self):
        over = build_prompt(facts_for(REQ_OVER), "en")
        self.assertEqual(over.count("a little over the user's budget"), 1)
        self.assertEqual(over.count("within the user's budget"), 4)
        none = build_prompt(facts_for(REQ_NONE), "en")
        self.assertNotIn("a little over", none.split("WHAT TO WRITE")[0])
        self.assertEqual(none.count("within the user's budget"), 5)
        no_budget = build_prompt(
            facts_for({"min_seats": 5, "usage": ["family"]}), "en"
        )
        self.assertNotIn('"budget":', no_budget)

    def test_tone_variety_and_no_flaw_claims_are_asked_for(self):
        prompt = build_prompt(facts_for(REQ_NONE), "en").lower()
        for phrase in [
            "friendly",
            "word for word",
            "never say that a car has no flaws",
            "the other model",
        ]:
            self.assertIn(phrase, prompt)

    def test_car_ids_and_scores_are_not_sent(self):
        prompt = build_prompt(facts_for(REQ_NONE), "en")
        self.assertNotIn("car_id", prompt)
        self.assertNotRegex(prompt, r"\bscore\b")


if __name__ == "__main__":
    unittest.main()
