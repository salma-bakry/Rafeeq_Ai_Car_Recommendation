"""
Tests for 4c-3: the groundedness checker and the plain-Python fallback reply.
No API calls. Run from the project root:
    python -m unittest tests.test_grounding -v
"""

import re
import unittest

from app.answering.facts import build_facts
from app.answering.grounding import (
    check_against_facts,
    check_car_text,
    check_reply,
    detect_language,
    fallback_reply,
    find_numbers,
)
from app.recommendation.recommender import recommend

REQ_OVER = {
    "max_price": 1_500_000,
    "min_seats": 5,
    "usage": ["family"],
}  # one car +0.3% over
REQ_NONE = {"max_price": 3_000_000, "usage": ["family"]}  # none over budget
REQ_EV = {"max_price": 2_000_000, "usage": ["performance"]}  # all EVs
REQ_USED = {"max_price": 600_000, "condition": "Used", "usage": ["budget"]}
REQ_NO_BUDGET = {"min_seats": 5, "usage": ["family"]}
REQ_BRAND = {"brand": "Toyota"}
REQ_NO_MATCH = {"max_price": 200_000}


def facts_for(req):
    return build_facts(req, recommend(req))


def values(text):
    return [n["value"] for n in find_numbers(text)]


class TestFindNumbers(unittest.TestCase):

    def test_plain_numbers(self):
        self.assertEqual(values("The price is 1,500,000 EGP"), [1_500_000])
        self.assertEqual(
            values("2026 model, 539 L, 0.3% over"), [2026, 539, 0.3]
        )
        self.assertEqual(values("26,000 km"), [26_000])

    def test_thousands_separated_by_spaces(self):
        self.assertEqual(values("costs 1 500 000 EGP"), [1_500_000])
        self.assertEqual(values("costs 1\u00a0500\u00a0000 EGP"), [1_500_000])
        # a space between two separate numbers is NOT a separator unless the 2nd part has 3 digits
        self.assertEqual(values("7 seats, 5 airbags"), [7, 5])
        self.assertEqual(values("5 seats 39 L"), [5, 39])

    def test_million_and_thousand_words_are_marked_approximate(self):
        for text, value in [
            ("about 1.5 million", 1.5e6),
            ("1.5M EGP", 1.5e6),
            ("around 900k", 9e5),
            ("900 ألف جنيه", 9e5),
            ("١٫٥ مليون", 1.5e6),
        ]:
            with self.subTest(text=text):
                found = find_numbers(text)
                self.assertEqual(len(found), 1)
                self.assertAlmostEqual(found[0]["value"], value)
                self.assertTrue(found[0]["approx"])

    def test_km_is_not_read_as_thousand(self):
        found = find_numbers("3 km away")
        self.assertEqual(
            [(n["value"], n["approx"]) for n in found], [(3, False)]
        )

    def test_unit_labels_do_not_count_as_numbers(self):
        for text, expected in [
            ("9.1 L/100km", [9.1]),
            ("17.5 kWh/100km", [17.5]),
            ("9.1 liters per 100 km", [9.1]),
            ("9.1 لتر/100 كم", [9.1]),
            ("17.5 كيلوواط ساعة/100 كم", [17.5]),
        ]:
            with self.subTest(text=text):
                self.assertEqual(values(text), expected)

    def test_other_ways_to_write_per_100_km(self):
        # found in real Gemini output: "100" was read as a number and a good text was dropped
        for text, expected in [
            ("5.4 لتر في كل 100 كيلومتر", [5.4]),
            ("5.4 لتر لكل 100 كم", [5.4]),
            ("5.4 لترات لكل 100 كيلو", [5.4]),
            ("5.4 لتر/100 كيلومتر", [5.4]),
            ("17 كيلوواط ساعة لكل 100 كم", [17]),
            ("5.4 liters every 100 km", [5.4]),
            ("5.4 L per 100 kilometres", [5.4]),
            ("17 kWh per 100 km", [17]),
            ("5.4 L/100 kilometers", [5.4]),
        ]:
            with self.subTest(text=text):
                self.assertEqual(values(text), expected)

    def test_a_real_100_is_still_a_number(self):
        for text in [
            "mileage of 100 km",
            "it has 100 hp",
            "the hall 100 km away",
        ]:
            with self.subTest(text=text):
                self.assertEqual(values(text), [100])

    def test_arabic_digits(self):
        self.assertEqual(values("سعة الشنطة ٣٩٥ لتر"), [395])

    def test_spelled_out_numbers_next_to_a_spec_word(self):
        for text, expected in [
            ("seven seats", [7]),
            ("six airbags", [6]),
            ("ten percent", [10]),
            ("a million pounds", [1e6]),
            ("ستة وسايد", [6]),
            ("سبعة مقاعد", [7]),
        ]:
            with self.subTest(text=text):
                self.assertEqual(values(text), expected)

    def test_ordinary_words_are_not_numbers(self):
        for text in [
            "one of the cars",
            "the first one",
            "two good options",
            "no number here",
        ]:
            with self.subTest(text=text):
                self.assertEqual(values(text), [])

    def test_digits_with_million_are_not_counted_twice(self):
        self.assertEqual(values("1.5 million EGP"), [1.5e6])


ALLOWED = {1_500_000.0, 5.0, 539.0, 1.0, 2.0, 9.1, 2026.0}


class TestCheckReply(unittest.TestCase):

    def check(
        self,
        reply,
        allowed=ALLOWED,
        models=("Tucson",),
        names=("Hyundai Tucson Smart",),
        **kw,
    ):
        return check_reply(reply, allowed, set(models), list(names), **kw)

    def test_good_reply_passes(self):
        r = self.check(
            "1. Hyundai Tucson Smart (2026): 1,500,000 EGP, 5 seats, 539 L trunk, 9.1 L/100km"
        )
        self.assertTrue(r["ok"], r)

    def test_invented_price_is_caught(self):
        r = self.check("Hyundai Tucson Smart costs 1,550,000 EGP")
        self.assertFalse(r["ok"])
        self.assertIn("1,550,000", r["bad_numbers"])

    def test_invented_spec_is_caught(self):
        self.assertFalse(self.check("The Tucson has 7 airbags")["ok"])

    def test_plain_digits_must_match_exactly(self):
        self.assertFalse(self.check("about 9 L/100km")["ok"])

    def test_million_wording_is_allowed_within_one_percent(self):
        allowed = {1_505_000.0}
        self.assertTrue(
            self.check("about 1.5 million EGP", allowed)["ok"]
        )  # 0.3% off
        self.assertFalse(
            self.check("about 1.6 million EGP", allowed)["ok"]
        )  # 6% off
        self.assertFalse(
            self.check("about 1.55 million EGP", allowed)["ok"]
        )  # 3% off

    def test_digits_inside_car_names_are_ignored(self):
        allowed = {7.0}
        r = self.check(
            "The Hyundai Ioniq 5 has 7 seats",
            allowed,
            models=["Ioniq 5"],
            names=[],
        )
        self.assertTrue(r["ok"], r)
        # ...but a real "5" that is not allowed is still caught
        r = self.check(
            "The Hyundai Ioniq 5 has 5 seats",
            allowed,
            models=["Ioniq 5"],
            names=[],
        )
        self.assertFalse(r["ok"])
        self.assertEqual(r["bad_numbers"], ["5"])

    def test_digits_inside_trims_are_ignored(self):
        r = self.check(
            "BMW X1 sDrive18i costs 1,500,000 EGP",
            models=["X1"],
            names=["BMW X1 sDrive18i"],
        )
        self.assertTrue(r["ok"], r)

    def test_arabic_reply_with_name_digits(self):
        r = self.check(
            "ايونيك 5 فيها 7 مقاعد", {7.0}, models=["Ioniq 5"], names=[]
        )
        self.assertTrue(r["ok"], r)

    def test_a_car_that_was_not_shown_is_caught(self):
        r = self.check("The Tucson is nice, but the Sportage is bigger")
        self.assertFalse(r["ok"])
        self.assertEqual(r["unknown_cars"], ["Sportage"])

    def test_english_words_that_are_model_names_are_not_flagged(self):
        self.assertTrue(
            self.check("A superb choice, and a swift decision")["ok"]
        )

    def test_claims_the_dataset_cannot_support_are_caught(self):
        for text in [
            "It is very reliable",
            "great resale value",
            "cheap maintenance costs",
            "spare parts are easy to find",
            "comes with a 5-year warranty",
            "قطع غيارها متوفرة",
            "صيانتها رخيصة",
            "عليها ضمان",
            "عربية موثوقة",
        ]:
            with self.subTest(text=text):
                r = self.check(text, ALLOWED | {5.0})
                self.assertFalse(r["ok"], text)
                self.assertTrue(r["unsupported_claims"], text)

    def test_claims_that_a_car_has_no_flaws_are_caught(self):
        # taken from real Gemini output: the data says nothing about flaws, so "none" is invented too
        for text in [
            "There are no trade-offs to worry about.",
            "It distinguishes itself with the largest trunk, with no listed trade-offs.",
            "This car has no downsides at all.",
            "It has no real drawbacks.",
            "A flawless choice.",
            "It is a perfect family car.",
            "مش هتحس بأي عيوب تذكر فيها.",
            "العربية دي مفيش فيها عيوب",
            "عربية من غير عيوب",
            "خالية من العيوب",
        ]:
            with self.subTest(text=text):
                r = self.check(text, ALLOWED | {5.0})
                self.assertFalse(r["ok"], text)
                self.assertTrue(r["unsupported_claims"], text)

    def test_normal_mentions_of_trade_offs_are_fine(self):
        for text in [
            "Its trade-off is that it has the smallest trunk.",
            "The downside is the higher mileage.",
            "It has no sunroof option listed here.",
            "نقطة ضعفها إنها الأعلى في السعر",
        ]:
            with self.subTest(text=text):
                self.assertTrue(self.check(text)["ok"], text)

    def test_claim_check_can_be_switched_off(self):
        self.assertTrue(
            self.check("I have no data about maintenance", check_claims=False)[
                "ok"
            ]
        )


class TestAgainstFacts(unittest.TestCase):

    def good_reply(self, facts):
        lines = []
        for c in facts["cars"]:
            lines.append(
                f"{c['position']}. {c['name']} ({c['year']}): {c['price_egp']:,} EGP, "
                f"{c['seats']} seats, {c['trunk_capacity_l']} L trunk, "
                f"{c['airbags']} airbags, {c['fuel_consumption']} {c['fuel_consumption_unit']}"
            )
        for c in facts["cars"]:
            if "over_budget_pct" in c:
                lines.append(
                    f"Car {c['position']} is {c['over_budget_pct']}% above your budget; "
                    f"I allow up to {facts['budget_note']['flex_percent']}% above it."
                )
        return "\n".join(lines)

    def test_a_reply_built_from_the_facts_passes(self):
        for req in (REQ_OVER, REQ_NONE, REQ_EV, REQ_USED, REQ_NO_BUDGET):
            with self.subTest(req=req):
                facts = facts_for(req)
                r = check_against_facts(self.good_reply(facts), facts)
                self.assertTrue(r["ok"], r)

    def test_changing_one_price_makes_it_fail(self):
        facts = facts_for(REQ_OVER)
        reply = self.good_reply(facts)
        price = f"{facts['cars'][0]['price_egp']:,}"
        bad = reply.replace(price, f"{facts['cars'][0]['price_egp'] + 1:,}", 1)
        self.assertFalse(check_against_facts(bad, facts)["ok"])

    def test_the_ten_percent_is_rejected_when_no_car_is_over_budget(self):
        facts = facts_for(REQ_NONE)
        self.assertTrue(
            check_against_facts(self.good_reply(facts), facts)["ok"]
        )
        reply = (
            self.good_reply(facts) + "\nI allow up to 10% above your budget."
        )
        r = check_against_facts(reply, facts)
        self.assertFalse(r["ok"])
        self.assertIn("10", r["bad_numbers"])

    def test_the_ten_percent_is_accepted_when_a_car_is_over_budget(self):
        facts = facts_for(REQ_OVER)
        reply = self.good_reply(facts)
        self.assertIn("10%", reply)
        self.assertTrue(check_against_facts(reply, facts)["ok"])

    def test_the_number_of_cars_may_be_mentioned_but_not_a_wrong_count(self):
        facts = facts_for(REQ_NONE)
        self.assertEqual(len(facts["cars"]), 5)
        self.assertTrue(
            check_against_facts("I found 5 cars for you", facts)["ok"]
        )
        # NOTE: the check only knows "is this number somewhere in the facts", so a wrong count
        # that happens to equal a spec value (7 seats) would pass. 77 is in no row.
        self.assertFalse(
            check_against_facts("I found 77 cars for you", facts)["ok"]
        )

    def test_the_users_own_numbers_may_be_repeated(self):
        facts = facts_for(REQ_OVER)
        self.assertTrue(
            check_against_facts(
                "For your 1,500,000 EGP budget and 5 seats", facts
            )["ok"]
        )


class TestCarText(unittest.TestCase):
    """The short "why" text of ONE car is checked against that car's own numbers only."""

    def setUp(self):
        self.facts = facts_for(REQ_OVER)
        self.cars = self.facts["cars"]
        self.c1, self.c2 = self.cars[0], self.cars[1]
        self.flagged = next(c for c in self.cars if "over_budget_pct" in c)
        self.assertNotEqual(self.c1["price_egp"], self.c2["price_egp"])

    def check(self, text, car=None, language="en"):
        return check_car_text(text, car or self.c1, self.facts, language)

    def test_a_text_using_the_cars_own_numbers_passes(self):
        text = (
            f"With {self.c1['seats']} seats and a {self.c1['trunk_capacity_l']} L trunk, "
            f"it suits a big family."
        )
        self.assertTrue(self.check(text)["ok"], self.check(text))

    def test_a_real_number_from_ANOTHER_car_is_caught(self):
        # the gap left by 4c-3: the price is in the facts, but it belongs to car 2
        text = f"It costs {self.c2['price_egp']:,} EGP."
        r = self.check(text)
        self.assertFalse(r["ok"])
        self.assertTrue(r["bad_numbers"])

    def test_mentioning_another_recommended_car_is_caught(self):
        other = next(
            c
            for c in self.cars
            if c["name"].split()[1] != self.c1["name"].split()[1]
        )
        model = other["name"].split()[1]
        r = self.check(f"It is roomier than the {model}.")
        self.assertFalse(r["ok"])
        self.assertTrue(r["unknown_cars"])

    def test_the_users_own_numbers_are_allowed(self):
        self.assertTrue(
            self.check("It fits your 1,500,000 EGP budget and your 5 seats.")[
                "ok"
            ]
        )

    def test_the_over_budget_numbers_only_for_the_flagged_car(self):
        text = "It is 0.3% above your budget, and I accept up to 10% above."
        self.assertTrue(
            self.check(text, self.flagged)["ok"], self.check(text, self.flagged)
        )
        r = self.check(text, self.c1)
        self.assertFalse(r["ok"])
        self.assertIn("10", r["bad_numbers"])

    def test_internal_names_are_caught(self):
        for text in [
            "It is the lowest_price option.",
            "It has the largest_trunk here.",
            "most_airbags in the list",
        ]:
            with self.subTest(text=text):
                r = self.check(text)
                self.assertFalse(r["ok"])
                self.assertTrue(r["leaked_keys"])

    def test_claims_are_caught(self):
        self.assertFalse(self.check("It is very reliable.")["ok"])

    def test_english_words_inside_arabic_text_are_caught(self):
        for text in [
            "العربية دي تعتبر newest",
            "فيها 6 airbags",
            "ناقل الحركة Automatic",
        ]:
            with self.subTest(text=text):
                r = self.check(text, language="ar")
                self.assertFalse(r["ok"], text)
                self.assertTrue(r["foreign_words"])

    def test_arabic_text_with_the_car_name_and_units_passes(self):
        text = (
            f"{self.c1['name']} فيها {self.c1['seats']} مقاعد وشنطة {self.c1['trunk_capacity_l']} لتر، "
            f"مناسبة لعيلة كبيرة. وسعرها {self.c1['price_egp']:,} EGP وممشاها بالـ km قليل وهي SUV."
        )
        self.assertTrue(
            self.check(text, language="ar")["ok"],
            self.check(text, language="ar"),
        )

    def test_the_foreign_word_check_is_off_for_english(self):
        self.assertTrue(
            self.check(
                f"It has {self.c1['airbags']} airbags and an Automatic gearbox."
            )["ok"]
        )


class TestDetectLanguage(unittest.TestCase):

    def test_detect(self):
        self.assertEqual(detect_language("عايز عربية عائلية"), "ar")
        self.assertEqual(detect_language("I need a family car"), "en")
        self.assertEqual(detect_language("عايز Toyota تحت مليون"), "ar")
        self.assertEqual(detect_language("1.5 million"), "en")


class TestFallback(unittest.TestCase):
    """The fallback is built only from the facts, so it must ALWAYS pass the checker."""

    SCENARIOS = [
        REQ_OVER,
        REQ_NONE,
        REQ_EV,
        REQ_USED,
        REQ_NO_BUDGET,
        REQ_BRAND,
        {"usage": ["performance"]},
        {"max_price": 800_000, "usage": ["budget"]},
        {"fuel_type": "Diesel"},
        {"body_type": "SUV", "max_price": 2_500_000},
    ]

    def test_always_passes_the_checker_in_both_languages(self):
        for req in self.SCENARIOS:
            for language in ("en", "ar"):
                with self.subTest(req=req, language=language):
                    facts = facts_for(req)
                    reply = fallback_reply(facts, language)
                    r = check_against_facts(reply, facts)
                    self.assertTrue(r["ok"], f"{r}\n{reply}")

    def test_every_recommended_car_is_listed_in_order(self):
        facts = facts_for(REQ_OVER)
        reply = fallback_reply(facts, "en")
        positions = [reply.index(c["name"]) for c in facts["cars"]]
        self.assertEqual(positions, sorted(positions))

    def test_ten_percent_appears_only_when_a_car_is_over_budget(self):
        over = fallback_reply(facts_for(REQ_OVER), "en")
        none = fallback_reply(facts_for(REQ_NONE), "en")
        self.assertIn("10%", over)
        self.assertIn("0.3%", over)
        self.assertNotIn("10%", none)
        self.assertNotIn("budget of", none)
        self.assertNotIn("above", none)

    def test_arabic_fallback_is_arabic_and_english_one_is_not(self):
        facts = facts_for(REQ_NONE)
        self.assertTrue(
            re.search(r"[\u0600-\u06FF]", fallback_reply(facts, "ar"))
        )
        self.assertFalse(
            re.search(r"[\u0600-\u06FF]", fallback_reply(facts, "en"))
        )

    def test_units_follow_the_fuel_type(self):
        self.assertIn("kWh/100km", fallback_reply(facts_for(REQ_EV), "en"))
        self.assertNotIn("kWh/100km", fallback_reply(facts_for(REQ_OVER), "en"))
        self.assertIn("L/100km", fallback_reply(facts_for(REQ_OVER), "en"))

    def test_used_cars_show_mileage(self):
        self.assertIn(" km", fallback_reply(facts_for(REQ_USED), "en"))

    def test_no_match_message(self):
        facts = facts_for(REQ_NO_MATCH)
        self.assertEqual(facts["cars"], [])
        for language in ("en", "ar"):
            reply = fallback_reply(facts, language)
            self.assertTrue(check_against_facts(reply, facts)["ok"])
            self.assertIn("200,000", reply)

    def test_nothing_invented_in_the_empty_requirements_case(self):
        facts = build_facts({}, recommend({}))
        self.assertTrue(
            check_against_facts(fallback_reply(facts, "en"), facts)["ok"]
        )


if __name__ == "__main__":
    unittest.main()
