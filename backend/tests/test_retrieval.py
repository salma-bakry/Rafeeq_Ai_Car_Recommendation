"""
Tests for 4c-1: retrieval (find the dataset rows for a car the user means).
No API calls. Run from the project root:
    python -m unittest tests.test_retrieval -v

Expected values below were read from data/processed/cars_clean.csv and written by hand,
so these tests check the retrieval code against the data, not against itself.
"""

import json
import math
import unittest

import pandas as pd

from app import config

from app.catalog.retrieval import field_values, get_rows, resolve_cars

DF = pd.read_csv(config.CLEAN_CARS_CSV)
SHOWN = [
    28,
    35,
    282,
]  # a pretend "last_results": a Tucson, an EV (Ioniq 5), a Tucson


def models_in(result):
    return {
        (g["rows"][0]["brand"], g["rows"][0]["model"]) for g in result["groups"]
    }


class TestGetRows(unittest.TestCase):

    def test_same_order_as_ids_and_unknown_ids_skipped(self):
        rows = get_rows([282, 28, 999999])
        self.assertEqual([r["car_id"] for r in rows], [282, 28])

    def test_rows_have_all_the_fields_the_explanation_needs(self):
        row = get_rows([28])[0]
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
            "horsepower",
            "airbags",
            "fuel_consumption",
            "fuel_consumption_unit",
            "transmission",
            "fuel_type",
            "body_type",
            "engine_cc",
            "mileage_km",
            "is_ev",
        ]:
            self.assertIn(key, row)

    def test_values_match_the_csv(self):
        for car_id in (28, 282, 35):
            row = get_rows([car_id])[0]
            expected = DF[DF.car_id == car_id].iloc[0]
            self.assertEqual(row["price_egp"], int(expected.price_egp))
            self.assertEqual(row["brand"], expected.brand)
            self.assertEqual(row["model"], expected.model)
            self.assertAlmostEqual(
                row["fuel_consumption"], float(expected.fuel_consumption)
            )

    def test_no_nan_and_json_safe(self):
        rows = get_rows(DF.car_id.tolist())  # every car in the dataset
        self.assertEqual(len(rows), len(DF))
        for row in rows:
            for key, value in row.items():
                if isinstance(value, float):
                    self.assertFalse(
                        math.isnan(value),
                        f"NaN in {key} for car {row['car_id']}",
                    )
        json.dumps(rows)  # fails on numpy types

    def test_ev_has_no_engine_cc_and_kwh_unit(self):
        ev = get_rows([35])[0]  # Hyundai Ioniq 5
        self.assertTrue(ev["is_ev"])
        self.assertIsNone(ev["engine_cc"])
        self.assertEqual(ev["fuel_consumption_unit"], "kWh/100km")

    def test_petrol_car_uses_liters_unit(self):
        row = get_rows([28])[0]
        self.assertFalse(row["is_ev"])
        self.assertEqual(row["fuel_consumption_unit"], "L/100km")


class TestFieldValues(unittest.TestCase):

    def test_constant_field_gives_one_value(self):
        rows = resolve_cars("What is the trunk size of the Tucson?")["groups"][
            0
        ]["rows"]
        self.assertEqual(field_values(rows, "trunk_capacity_l"), [539])

    def test_varying_field_gives_every_distinct_value(self):
        rows = resolve_cars("Tell me about the Corolla")["groups"][0]["rows"]
        self.assertEqual(field_values(rows, "airbags"), [4, 6, 7])

    def test_none_values_are_ignored(self):
        rows = get_rows([35])
        self.assertEqual(field_values(rows, "engine_cc"), [])


class TestFindByName(unittest.TestCase):

    def test_model_name_returns_all_rows_of_that_model(self):
        r = resolve_cars("What is the trunk size of the Tucson?")
        self.assertEqual(r["status"], "ok")
        self.assertEqual(models_in(r), {("Hyundai", "Tucson")})
        self.assertEqual(
            sorted(x["car_id"] for x in r["groups"][0]["rows"]),
            [28, 29, 282, 328, 366],
        )

    def test_case_and_typos(self):
        for text in ["tucson price", "TUCSON PRICE", "how much is the Tucsun?"]:
            with self.subTest(text=text):
                self.assertEqual(
                    models_in(resolve_cars(text)), {("Hyundai", "Tucson")}
                )

    def test_longest_name_wins(self):
        cross = resolve_cars("Is the Corolla Cross automatic?")
        self.assertEqual(models_in(cross), {("Toyota", "Corolla Cross")})
        plain = resolve_cars("Is the Corolla automatic?")
        self.assertEqual(models_in(plain), {("Toyota", "Corolla")})
        self.assertEqual(len(plain["groups"][0]["rows"]), 10)

    def test_hyphen_and_spacing_variants(self):
        self.assertEqual(
            models_in(resolve_cars("x trail trunk")), {("Nissan", "X-Trail")}
        )
        self.assertEqual(
            models_in(resolve_cars("Is the X-Trail good?")),
            {("Nissan", "X-Trail")},
        )

    def test_partial_and_spaced_names(self):
        cases = {
            "tiggo 7 trunk": ("Chery", "Tiggo 7 Pro"),
            "song plus price": ("BYD", "Song Plus DM-i"),
            "hyundai i10 price": ("Hyundai", "Grand i10"),
            "MG 4 range": ("MG", "MG4"),
            "is the GLC good": ("Mercedes-Benz", "GLC 200"),
            "sandero price": ("Renault", "Sandero Stepway"),
            "BMW X 3 trunk": ("BMW", "X3"),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(models_in(resolve_cars(text)), {expected})

    def test_tiggo_alone_asks_which_model(self):
        r = resolve_cars("how much is the Tiggo?")
        self.assertEqual(r["status"], "brand_only")
        self.assertEqual(r["brands"], ["Chery"])

    def test_two_models_in_one_message(self):
        r = resolve_cars("Which has more space, the Tucson or the Sportage?")
        self.assertEqual(r["status"], "ok")
        self.assertEqual(
            models_in(r), {("Hyundai", "Tucson"), ("Kia", "Sportage")}
        )

    def test_trim_narrows_the_rows(self):
        r = resolve_cars("What is the price of the Tucson Premium?")
        rows = r["groups"][0]["rows"]
        self.assertEqual({x["trim"] for x in rows}, {"Premium"})
        self.assertEqual(sorted(x["car_id"] for x in rows), [29, 366])

    def test_brand_only_asks_for_a_model(self):
        r = resolve_cars("How much is a Toyota?")
        self.assertEqual(r["status"], "brand_only")
        self.assertEqual(r["brands"], ["Toyota"])
        self.assertEqual(r["groups"], [])

    def test_digit_only_model_needs_its_brand(self):
        self.assertEqual(
            models_in(resolve_cars("price of the Peugeot 2008")),
            {("Peugeot", "2008")},
        )
        # "2008" alone is probably a year, not a car
        self.assertEqual(
            resolve_cars("a 2008 model please")["status"], "not_found"
        )

    def test_nothing_found(self):
        for text in [
            "What is the weather today?",
            "I want a family car",
            "family safety budget",
            "a grand total",
            "a grand family car",
            "is it comfortable",
        ]:
            with self.subTest(text=text):
                self.assertEqual(resolve_cars(text)["status"], "not_found")


class TestArabic(unittest.TestCase):

    def test_arabic_model_names(self):
        cases = {
            "سعة شنطة التوسان كام؟": ("Hyundai", "Tucson"),
            "ايه سعر كورولا كروس": ("Toyota", "Corolla Cross"),
            "الكورولا اوتوماتيك؟": ("Toyota", "Corolla"),
            "عايز اعرف عن السبورتاج": ("Kia", "Sportage"),
            "بكام صني": ("Nissan", "Sunny"),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(models_in(resolve_cars(text)), {expected})

    def test_arabic_brand_only(self):
        r = resolve_cars("بكام تويوتا")
        self.assertEqual(r["status"], "brand_only")
        self.assertEqual(r["brands"], ["Toyota"])

    def test_prefixes_and_spelling_variants(self):
        for text in ["والتوسان كويسة؟", "بالتوسان فيها كام وسادة", "توسان"]:
            with self.subTest(text=text):
                self.assertEqual(
                    models_in(resolve_cars(text)), {("Hyundai", "Tucson")}
                )

    def test_arabic_digits_are_understood(self):
        self.assertEqual(
            models_in(resolve_cars("بيجو ٢٠٠٨")), {("Peugeot", "2008")}
        )


class TestOrdinals(unittest.TestCase):

    def test_english_ordinals_use_last_results(self):
        for text, expected_id in [
            ("Is the first one automatic?", 28),
            ("How much is the second one?", 35),
            ("What is the fuel consumption of the third one?", 282),
            ("price of option 2", 35),
        ]:
            with self.subTest(text=text):
                r = resolve_cars(text, SHOWN)
                self.assertEqual(r["status"], "ok")
                self.assertEqual(
                    [x["car_id"] for g in r["groups"] for x in g["rows"]],
                    [expected_id],
                )

    def test_arabic_ordinals(self):
        for text, expected_id in [
            ("سعر الأولى كام", 28),
            ("استهلاك البنزين في التانية كام؟", 35),
            ("التالتة اوتوماتيك؟", 282),
        ]:
            with self.subTest(text=text):
                r = resolve_cars(text, SHOWN)
                self.assertEqual(
                    [x["car_id"] for g in r["groups"] for x in g["rows"]],
                    [expected_id],
                )

    def test_an_ordinal_label_names_the_exact_version(self):
        # two cars of the same model can be in the list: "the DFSK 580" would be ambiguous
        r = resolve_cars("How much is the second one?", SHOWN)
        row = r["groups"][0]["rows"][0]
        self.assertEqual(
            r["groups"][0]["label"],
            f"{row['brand']} {row['model']} {row['trim']} ({row['year']}, {row['condition']})",
        )

    def test_two_ordinals_give_two_groups_in_order(self):
        r = resolve_cars("Compare the third one and the first one", SHOWN)
        self.assertEqual(
            [g["rows"][0]["car_id"] for g in r["groups"]], [282, 28]
        )

    def test_ordinal_without_any_shown_cars(self):
        self.assertEqual(
            resolve_cars("Is the first one automatic?", [])["status"],
            "no_results",
        )
        self.assertEqual(
            resolve_cars("Is the first one automatic?")["status"], "no_results"
        )

    def test_ordinal_out_of_range(self):
        self.assertEqual(
            resolve_cars("Tell me about the third one", [28, 35])["status"],
            "out_of_range",
        )


class TestQuestionSet(unittest.TestCase):
    """Retrieval must hand over rows that contain the right fact. (Answer wording is 4c-3.)"""

    CASES = [
        ("What is the trunk size of the Tucson?", "trunk_capacity_l", [539]),
        ("How many seats does the Tucson have?", "seats", [5]),
        (
            "What is the trunk capacity of the Sportage?",
            "trunk_capacity_l",
            [543],
        ),
        ("Is the Hilux a pickup?", "body_type", ["Pickup"]),
        ("Is the Atto 3 electric?", "fuel_type", ["Electric"]),
        ("How many seats does the Xpander have?", "seats", [7]),
        ("How many airbags does the Corolla have?", "airbags", [4, 6, 7]),
        ("What fuel does the Corolla use?", "fuel_type", ["Hybrid", "Petrol"]),
        ("سعة شنطة كورولا كروس كام؟", "trunk_capacity_l", [487]),
        ("كام مقعد في الاكسباندر؟", "seats", [7]),
    ]

    def test_rows_contain_the_expected_fact(self):
        for question, field, expected in self.CASES:
            with self.subTest(question=question):
                r = resolve_cars(question)
                self.assertEqual(r["status"], "ok", question)
                self.assertEqual(len(r["groups"]), 1)
                self.assertEqual(
                    field_values(r["groups"][0]["rows"], field), expected
                )


if __name__ == "__main__":
    unittest.main()
