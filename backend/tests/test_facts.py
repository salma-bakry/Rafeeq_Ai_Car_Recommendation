"""
Tests for 4c-2: build_facts - the ONLY information the explanation LLM will see.
No API calls. Run from the project root:
    python -m unittest tests.test_facts -v
"""

import json
import unittest

import pandas as pd

from app import config

from app.answering.facts import build_facts, compute_highlights, facts_numbers
from app.recommendation.recommender import recommend

DF = pd.read_csv(config.CLEAN_CARS_CSV).set_index("car_id")

REQ_OVER = {
    "max_price": 1_500_000,
    "min_seats": 5,
    "usage": ["family"],
}  # one car is +0.3% over
REQ_NONE = {"max_price": 3_000_000, "usage": ["family"]}  # nothing over budget
REQ_EV = {"max_price": 2_000_000, "usage": ["performance"]}  # all five are EVs
REQ_USED = {"max_price": 600_000, "condition": "Used", "usage": ["budget"]}


def facts_for(req):
    return build_facts(req, recommend(req))


class TestBuildFacts(unittest.TestCase):

    def test_one_entry_per_recommended_car_in_order(self):
        results = recommend(REQ_OVER)
        facts = build_facts(REQ_OVER, results)
        self.assertEqual(
            [c["car_id"] for c in facts["cars"]], results.car_id.tolist()
        )
        self.assertEqual(
            [c["position"] for c in facts["cars"]], [1, 2, 3, 4, 5]
        )

    def test_values_come_from_the_dataset(self):
        for car in facts_for(REQ_OVER)["cars"]:
            row = DF.loc[car["car_id"]]
            self.assertEqual(car["price_egp"], int(row.price_egp))
            self.assertEqual(car["year"], int(row.year))
            self.assertEqual(car["seats"], int(row.seats))
            self.assertEqual(car["trunk_capacity_l"], int(row.trunk_capacity_l))
            self.assertEqual(car["airbags"], int(row.airbags))
            self.assertEqual(car["horsepower"], int(row.horsepower))
            self.assertAlmostEqual(
                car["fuel_consumption"], float(row.fuel_consumption)
            )
            self.assertEqual(car["transmission"], row.transmission)

    def test_name_is_brand_model_trim(self):
        for car in facts_for(REQ_OVER)["cars"]:
            row = DF.loc[car["car_id"]]
            self.assertEqual(car["name"], f"{row.brand} {row.model} {row.trim}")

    def test_requirements_keep_only_what_the_user_said(self):
        facts = facts_for(REQ_OVER)
        self.assertEqual(
            facts["requirements"],
            {"max_price": 1_500_000, "min_seats": 5, "usage": ["family"]},
        )

    def test_json_safe(self):
        json.dumps(facts_for(REQ_OVER), ensure_ascii=False)

    def test_empty_results(self):
        facts = build_facts(
            {"max_price": 200_000}, recommend({"max_price": 200_000})
        )
        self.assertEqual(facts["cars"], [])
        self.assertNotIn("budget_note", facts)


class TestOverBudgetRule(unittest.TestCase):
    """The +10% is mentioned only when a shown car is really over budget."""

    def test_over_budget_car_is_flagged_with_its_percentage(self):
        facts = facts_for(REQ_OVER)
        flagged = [c for c in facts["cars"] if "over_budget_pct" in c]
        self.assertEqual(len(flagged), 1)
        self.assertAlmostEqual(flagged[0]["over_budget_pct"], 0.3)
        self.assertGreater(flagged[0]["price_egp"], REQ_OVER["max_price"])

    def test_budget_note_names_the_flagged_position_and_the_flex(self):
        facts = facts_for(REQ_OVER)
        note = facts["budget_note"]
        flagged = [
            c["position"] for c in facts["cars"] if "over_budget_pct" in c
        ]
        self.assertEqual(note["positions_over_budget"], flagged)
        self.assertEqual(note["max_price"], 1_500_000)
        self.assertEqual(note["flex_percent"], 10)

    def test_cars_within_budget_carry_no_over_budget_field(self):
        for car in facts_for(REQ_OVER)["cars"]:
            if car["price_egp"] <= REQ_OVER["max_price"]:
                self.assertNotIn("over_budget_pct", car)

    def test_nothing_over_budget_means_no_note_and_no_flex_anywhere(self):
        facts = facts_for(REQ_NONE)
        self.assertNotIn("budget_note", facts)
        self.assertNotIn("10", json.dumps(facts["requirements"]))
        for car in facts["cars"]:
            self.assertNotIn("over_budget_pct", car)

    def test_no_budget_given_means_no_note(self):
        facts = facts_for({"min_seats": 5, "usage": ["family"]})
        self.assertNotIn("budget_note", facts)
        for car in facts["cars"]:
            self.assertNotIn("over_budget_pct", car)


class TestOptionalFields(unittest.TestCase):

    def test_ev_has_kwh_unit_and_no_engine_cc(self):
        for car in facts_for(REQ_EV)["cars"]:
            self.assertEqual(car["fuel_consumption_unit"], "kWh/100km")
            self.assertNotIn("engine_cc", car)

    def test_petrol_car_has_liters_unit_and_engine_cc(self):
        for car in facts_for(REQ_OVER)["cars"]:
            self.assertEqual(car["fuel_consumption_unit"], "L/100km")
            self.assertIn("engine_cc", car)

    def test_mileage_only_for_used_cars(self):
        for car in facts_for(REQ_OVER)["cars"]:
            if car["condition"] == "New":
                self.assertNotIn("mileage_km", car)
        used = [c for c in facts_for(REQ_USED)["cars"]]
        self.assertTrue(used, "test needs used cars")
        for car in used:
            self.assertEqual(car["condition"], "Used")
            self.assertIn("mileage_km", car)


def car(position, **kw):
    base = {"position": position, "condition": "New", "is_ev": False}
    base.update(kw)
    return base


class TestHighlights(unittest.TestCase):
    """Comparisons ('cheapest of these') are computed in Python, never guessed by the LLM."""

    def test_extremes_get_their_highlights(self):
        cars = [
            car(
                1,
                price_egp=900,
                trunk_capacity_l=400,
                airbags=6,
                horsepower=100,
                year=2024,
                seats=5,
                fuel_consumption=7.0,
            ),
            car(
                2,
                price_egp=800,
                trunk_capacity_l=500,
                airbags=4,
                horsepower=150,
                year=2025,
                seats=7,
                fuel_consumption=8.0,
            ),
        ]
        compute_highlights(cars)
        self.assertEqual(
            sorted(cars[0]["highlights"]),
            ["lowest_fuel_consumption", "most_airbags"],
        )
        self.assertEqual(
            sorted(cars[1]["highlights"]),
            sorted(
                [
                    "lowest_price",
                    "most_powerful",
                    "most_seats",
                    "largest_trunk",
                    "newest",
                ]
            ),
        )

    def test_the_worst_values_become_lowlights(self):
        cars = [
            car(
                1,
                price_egp=900,
                trunk_capacity_l=400,
                airbags=6,
                horsepower=100,
                year=2024,
                seats=5,
                fuel_consumption=7.0,
            ),
            car(
                2,
                price_egp=800,
                trunk_capacity_l=500,
                airbags=4,
                horsepower=150,
                year=2025,
                seats=7,
                fuel_consumption=8.0,
            ),
        ]
        compute_highlights(cars)
        self.assertEqual(
            sorted(cars[0]["lowlights"]),
            sorted(
                [
                    "highest_price",
                    "smallest_trunk",
                    "least_powerful",
                    "oldest",
                    "fewest_seats",
                ]
            ),
        )
        self.assertEqual(
            sorted(cars[1]["lowlights"]),
            sorted(["fewest_airbags", "highest_fuel_consumption"]),
        )

    def test_a_middle_car_has_neither(self):
        cars = [
            car(1, price_egp=800),
            car(2, price_egp=900),
            car(3, price_egp=1000),
        ]
        compute_highlights(cars)
        self.assertEqual(cars[0]["highlights"], ["lowest_price"])
        self.assertEqual(cars[2]["lowlights"], ["highest_price"])
        self.assertNotIn("highlights", cars[1])
        self.assertNotIn("lowlights", cars[1])

    def test_no_lowlight_when_all_values_are_equal(self):
        cars = [car(1, price_egp=800), car(2, price_egp=800)]
        compute_highlights(cars)
        for c in cars:
            self.assertNotIn("lowlights", c)

    def test_evs_and_new_cars_get_no_lowlights_from_fuel_or_mileage(self):
        cars = [
            car(1, fuel_consumption=3.0, is_ev=True),
            car(2, fuel_consumption=8.0),
            car(3, fuel_consumption=7.0),
            car(4, condition="New", mileage_km=0),
            car(5, condition="Used", mileage_km=1),
            car(6, condition="Used", mileage_km=9),
        ]
        compute_highlights(cars)
        self.assertNotIn(
            "highest_fuel_consumption", cars[0].get("lowlights", [])
        )
        self.assertIn("highest_fuel_consumption", cars[1]["lowlights"])
        self.assertNotIn("highest_mileage", cars[3].get("lowlights", []))
        self.assertIn("highest_mileage", cars[5]["lowlights"])

    def test_ties_give_the_highlight_to_every_tied_car(self):
        cars = [
            car(i, price_egp=p)
            for i, p in enumerate([800, 800, 900, 950, 1000], start=1)
        ]
        compute_highlights(cars)
        self.assertIn("lowest_price", cars[0]["highlights"])
        self.assertIn("lowest_price", cars[1]["highlights"])
        self.assertNotIn("lowest_price", cars[2].get("highlights", []))

    def test_a_best_value_shared_by_most_cars_is_not_a_highlight(self):
        # 4 of 5 cars have 6 airbags: "most airbags" says nothing about them, but the car with 4 IS different
        cars = [
            car(i, airbags=a) for i, a in enumerate([6, 6, 6, 6, 4], start=1)
        ]
        compute_highlights(cars)
        for c in cars[:4]:
            self.assertNotIn("highlights", c)
        self.assertEqual(cars[4]["lowlights"], ["fewest_airbags"])

    def test_a_worst_value_shared_by_most_cars_is_not_a_lowlight(self):
        cars = [
            car(i, airbags=a) for i, a in enumerate([8, 6, 6, 6, 6], start=1)
        ]
        compute_highlights(cars)
        self.assertEqual(cars[0]["highlights"], ["most_airbags"])
        for c in cars[1:]:
            self.assertNotIn("lowlights", c)

    def test_exactly_half_still_counts(self):
        cars = [
            car(1, price_egp=800),
            car(2, price_egp=800),
            car(3, price_egp=900),
            car(4, price_egp=900),
        ]
        compute_highlights(cars)
        self.assertIn("lowest_price", cars[0]["highlights"])
        self.assertIn("highest_price", cars[2]["lowlights"])

    def test_no_highlight_when_all_values_are_equal(self):
        cars = [car(1, price_egp=800, seats=5), car(2, price_egp=800, seats=5)]
        compute_highlights(cars)
        for c in cars:
            self.assertEqual(c.get("highlights", []), [])

    def test_single_car_has_no_highlights(self):
        cars = [car(1, price_egp=800)]
        compute_highlights(cars)
        self.assertEqual(cars[0].get("highlights", []), [])

    def test_evs_are_left_out_of_fuel_consumption(self):
        # kWh and liters cannot be compared
        # the EV has the LOWEST number, so a bug that compares it would give it the highlight
        cars = [
            car(1, fuel_consumption=3.0, is_ev=True),
            car(2, fuel_consumption=8.0),
            car(3, fuel_consumption=7.0),
        ]
        compute_highlights(cars)
        self.assertNotIn(
            "lowest_fuel_consumption", cars[0].get("highlights", [])
        )
        self.assertNotIn(
            "lowest_fuel_consumption", cars[1].get("highlights", [])
        )
        self.assertIn("lowest_fuel_consumption", cars[2]["highlights"])

    def test_mileage_highlight_only_among_used_cars(self):
        # new cars have mileage 0 in the dataset, which would "win" if they were compared
        cars = [
            car(1, condition="Used", mileage_km=50_000),
            car(2, condition="Used", mileage_km=20_000),
            car(3, condition="New", mileage_km=0),
        ]
        compute_highlights(cars)
        self.assertIn("lowest_mileage", cars[1]["highlights"])
        self.assertNotIn("lowest_mileage", cars[2].get("highlights", []))

    def test_real_results_get_consistent_highlights(self):
        facts = facts_for(REQ_OVER)
        cheapest = min(c["price_egp"] for c in facts["cars"])
        for c in facts["cars"]:
            self.assertEqual(
                "lowest_price" in c.get("highlights", []),
                c["price_egp"] == cheapest,
            )


class TestFactsNumbers(unittest.TestCase):

    def test_contains_every_number_the_reply_may_use(self):
        facts = facts_for(REQ_OVER)
        numbers = facts_numbers(facts)
        for c in facts["cars"]:
            for field in [
                "price_egp",
                "year",
                "seats",
                "trunk_capacity_l",
                "airbags",
                "horsepower",
                "fuel_consumption",
                "position",
            ]:
                self.assertIn(float(c[field]), numbers, field)
        self.assertIn(1_500_000.0, numbers)  # the user's own budget
        self.assertIn(5.0, numbers)  # the user's own seat count
        self.assertIn(0.3, numbers)  # the over-budget percentage
        self.assertIn(
            10.0, numbers
        )  # the flexibility, because a car is over budget

    def test_does_not_contain_numbers_that_are_not_in_the_data(self):
        facts = facts_for(REQ_OVER)
        numbers = facts_numbers(facts)
        top_price = facts["cars"][0]["price_egp"]
        self.assertNotIn(float(top_price + 1), numbers)
        self.assertNotIn(float(top_price * 2), numbers)
        self.assertNotIn(123456.0, numbers)

    def test_car_id_is_not_a_usable_number(self):
        numbers = facts_numbers({"cars": [{"car_id": 987654, "price_egp": 5}]})
        self.assertEqual(numbers, {5.0})

    def test_booleans_and_none_are_not_numbers(self):
        numbers = facts_numbers(
            {"a": True, "b": None, "c": False, "d": [1, 2.5]}
        )
        self.assertEqual(numbers, {1.0, 2.5})


if __name__ == "__main__":
    unittest.main()
