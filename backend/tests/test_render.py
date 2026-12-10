"""
Tests for 4c-5: render_reply - Python writes the structure of the reply, the LLM only adds a short
"why" text under each car. No API calls. Run from the project root:
    python -m unittest tests.test_render -v
"""

import re
import unittest

from app.answering.facts import build_facts
from app.answering.grounding import check_against_facts
from app.recommendation.recommender import recommend
from app.answering.render import format_positions, render_reply

REQ_OVER = {
    "max_price": 1_500_000,
    "min_seats": 5,
    "usage": ["family"],
}  # car 4 is +0.3% over
REQ_NONE = {"max_price": 3_000_000, "usage": ["family"]}  # nothing over budget
REQ_EV = {"max_price": 2_000_000, "usage": ["performance"]}
REQ_USED = {"max_price": 600_000, "condition": "Used", "usage": ["budget"]}
REQ_NO_MATCH = {"max_price": 200_000}


def facts_for(req):
    return build_facts(req, recommend(req))


class TestStructure(unittest.TestCase):

    def test_every_car_is_listed_in_order_with_its_header(self):
        facts = facts_for(REQ_NONE)
        reply = render_reply(facts, {}, "en")
        last = -1
        for c in facts["cars"]:
            header = f"{c['position']}. {c['name']} ({c['year']}, {c['condition']}) - {c['price_egp']:,} EGP"
            self.assertIn(header, reply)
            self.assertGreater(reply.index(header), last)
            last = reply.index(header)

    def test_spec_line_has_the_main_specs_and_the_right_unit(self):
        facts = facts_for(REQ_OVER)
        reply = render_reply(facts, {}, "en")
        c = facts["cars"][0]
        for text in [
            f"{c['seats']} seats",
            f"trunk {c['trunk_capacity_l']} L",
            f"{c['airbags']} airbags",
            f"{c['fuel_consumption']:g} L/100km",
        ]:
            self.assertIn(text, reply)
        self.assertIn("kWh/100km", render_reply(facts_for(REQ_EV), {}, "en"))
        self.assertNotIn("kWh/100km", reply)

    def test_used_cars_show_their_mileage(self):
        self.assertIn(" km", render_reply(facts_for(REQ_USED), {}, "en"))

    def test_the_why_text_goes_under_its_own_car_only(self):
        facts = facts_for(REQ_NONE)
        reply = render_reply(
            facts, {2: "WHY-TWO text.", 4: "WHY-FOUR text."}, "en"
        )
        names = [c["name"] for c in facts["cars"]]
        i2, i3, i4 = (reply.index(f"{p}. {names[p-1]}") for p in (2, 3, 4))
        self.assertTrue(i2 < reply.index("WHY-TWO") < i3)
        self.assertTrue(
            i4 < reply.index("WHY-FOUR") < reply.index(f"5. {names[4]}")
        )
        self.assertEqual(reply.count("WHY-"), 2)

    def test_without_any_why_it_is_still_a_complete_reply(self):
        facts = facts_for(REQ_NONE)
        reply = render_reply(facts, {}, "en")
        self.assertIn("At a glance", reply)
        self.assertEqual(len(re.findall(r"^\d\. ", reply, flags=re.M)), 5)


class TestIntroAndClosing(unittest.TestCase):

    def test_a_custom_intro_and_closing_replace_the_default_ones(self):
        reply = render_reply(
            facts_for(REQ_NONE),
            {},
            "en",
            intro="Here is the comparison:",
            closing="Anything else?",
        )
        self.assertTrue(reply.startswith("Here is the comparison:"))
        self.assertTrue(reply.endswith("Anything else?"))
        self.assertNotIn("I found", reply)
        self.assertNotIn("narrow these down", reply)

    def test_the_intro_never_claims_the_cars_are_within_budget(self):
        for req in (REQ_OVER, REQ_NONE):
            for language in ("en", "ar"):
                reply = render_reply(facts_for(req), {}, language)
                self.assertNotIn("within your budget", reply)
                self.assertNotIn("في حدود الميزانية", reply)

    def test_few_results_say_only_n(self):
        facts = facts_for(REQ_NONE)
        facts["cars"] = facts["cars"][:2]
        self.assertIn("Only 2 cars", render_reply(facts, {}, "en"))
        facts["cars"] = facts["cars"][:1]
        self.assertIn("Only 1 car", render_reply(facts, {}, "en"))
        self.assertIn(
            "I found 5 cars", render_reply(facts_for(REQ_NONE), {}, "en")
        )

    def test_closing_question_has_no_numbers(self):
        for language in ("en", "ar"):
            last = (
                render_reply(facts_for(REQ_NONE), {}, language)
                .strip()
                .splitlines()[-1]
            )
            self.assertTrue(last.endswith("?") or last.endswith("؟"))
            self.assertFalse(re.search(r"\d", last))


class TestOverBudgetRule(unittest.TestCase):

    def test_only_the_over_budget_car_gets_the_line(self):
        facts = facts_for(REQ_OVER)
        reply = render_reply(facts, {}, "en")
        self.assertEqual(reply.count("Over budget"), 1)
        self.assertIn("0.3% above your budget of 1,500,000 EGP", reply)
        self.assertIn("up to 10% above the budget", reply)
        flagged = next(c for c in facts["cars"] if "over_budget_pct" in c)
        header_at = reply.index(f"{flagged['position']}. {flagged['name']}")
        self.assertLess(header_at, reply.index("Over budget"))

    def test_nothing_about_budget_flexibility_when_no_car_is_over(self):
        reply = render_reply(facts_for(REQ_NONE), {}, "en")
        for text in ["Over budget", "10%", "above", "budget of"]:
            self.assertNotIn(text, reply)

    def test_arabic_over_budget_line(self):
        reply = render_reply(facts_for(REQ_OVER), {}, "ar")
        self.assertIn("0.3%", reply)
        self.assertIn("10%", reply)
        self.assertNotIn("10%", render_reply(facts_for(REQ_NONE), {}, "ar"))


class TestAtAGlance(unittest.TestCase):

    def test_it_names_the_car_that_is_best_and_its_value(self):
        facts = facts_for(REQ_NONE)
        reply = render_reply(facts, {}, "en")
        glance = reply[reply.index("At a glance") :]
        cheapest = min(c["price_egp"] for c in facts["cars"])
        positions = [
            c["position"] for c in facts["cars"] if c["price_egp"] == cheapest
        ]
        line = next(
            l for l in glance.splitlines() if l.startswith("- Lowest price")
        )
        self.assertIn(f"{cheapest:,} EGP", line)
        for p in positions:
            self.assertRegex(line, rf"\b{p}\b")

    def test_ties_are_listed_together(self):
        facts = facts_for(REQ_NONE)
        for c in facts["cars"]:
            c.pop("highlights", None)
            c.pop("lowlights", None)
        facts["cars"][0]["highlights"] = ["largest_trunk"]
        facts["cars"][1]["highlights"] = ["largest_trunk"]
        line = next(
            l
            for l in render_reply(facts, {}, "en").splitlines()
            if "Largest trunk" in l
        )
        self.assertIn("cars 1 and 2", line)

    def test_how_positions_are_written(self):
        self.assertEqual(format_positions([2], False), "car 2")
        self.assertEqual(format_positions([1, 2], False), "cars 1 and 2")
        self.assertEqual(format_positions([1, 2, 3], False), "cars 1, 2 and 3")
        self.assertEqual(format_positions([4], True), "العربية رقم 4")
        self.assertEqual(format_positions([1, 2, 3], True), "العربيات 1 و2 و3")

    def test_no_comparison_line_for_a_value_most_cars_share(self):
        # REQ_NONE: 4 of the 5 cars have 8 airbags, so "most airbags" is not a useful comparison
        facts = facts_for(REQ_NONE)
        self.assertEqual(
            sorted(c["airbags"] for c in facts["cars"]), [7, 8, 8, 8, 8]
        )
        self.assertNotIn("Most airbags", render_reply(facts, {}, "en"))
        # ...but the one car that IS different shows up in the prompt as a trade-off
        from app.answering.explain import build_prompt

        self.assertIn(
            "the fewest airbags of these cars", build_prompt(facts, "en")
        )

    def test_no_section_for_a_single_car(self):
        facts = facts_for(REQ_NONE)
        facts["cars"] = facts["cars"][:1]
        self.assertNotIn("At a glance", render_reply(facts, {}, "en"))


class TestArabic(unittest.TestCase):

    def test_arabic_reply_uses_arabic_labels_and_units(self):
        reply = render_reply(facts_for(REQ_NONE), {}, "ar")
        for text in ["جنيه", "مقاعد", "بنظرة سريعة"]:
            self.assertIn(text, reply)
        for english in [
            "EGP",
            "seats",
            "At a glance",
            "Automatic",
            "airbags",
            "Petrol",
        ]:
            self.assertNotIn(english, reply)

    def test_arabic_labels_for_ev_and_used(self):
        self.assertIn(
            "كيلوواط ساعة/100 كم", render_reply(facts_for(REQ_EV), {}, "ar")
        )
        reply = render_reply(facts_for(REQ_USED), {}, "ar")
        self.assertIn("مستعملة", reply)
        self.assertIn(" كم", reply)


class TestAlwaysGroundedAndClean(unittest.TestCase):

    SCENARIOS = [
        REQ_OVER,
        REQ_NONE,
        REQ_EV,
        REQ_USED,
        {"min_seats": 5, "usage": ["family"]},
        {"brand": "Toyota"},
        {"brand": "BMW"},
        {"usage": ["performance"]},
        {"max_price": 800_000, "usage": ["budget", "city"]},
    ]

    def test_passes_the_checker_and_leaks_no_internal_names(self):
        for req in self.SCENARIOS:
            for language in ("en", "ar"):
                with self.subTest(req=req, language=language):
                    facts = facts_for(req)
                    reply = render_reply(facts, {}, language)
                    check = check_against_facts(reply, facts)
                    self.assertTrue(check["ok"], f"{check}\n{reply}")
                    self.assertEqual(
                        re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", reply), []
                    )

    def test_no_match_message(self):
        facts = facts_for(REQ_NO_MATCH)
        for language in ("en", "ar"):
            reply = render_reply(facts, {}, language)
            self.assertIn("200,000", reply)
            self.assertTrue(check_against_facts(reply, facts)["ok"])


if __name__ == "__main__":
    unittest.main()
