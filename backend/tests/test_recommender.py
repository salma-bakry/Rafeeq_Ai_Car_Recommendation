"""Tests for app/recommendation/recommender.py.

Run from the ``backend/`` folder::

    python -m unittest tests.test_recommender
"""

import unittest

from app.catalog.dataset import CARS as df
from app.recommendation import recommender as R
from app.recommendation.recommender import recommend

CONTRACT_COLS = [
    "car_id",
    "brand",
    "model",
    "trim",
    "year",
    "condition",
    "price_egp",
    "over_budget_pct",
    "seats",
    "transmission",
    "fuel_type",
    "score",
]
by_id = df.set_index("car_id")


class TestRecommender(unittest.TestCase):
    """Behaviour checks of ``recommend``; every failed check is reported."""

    def test_recommender_behaviour(self):
        failures = []

        def check(name, ok, detail=""):
            if not ok:
                failures.append(f"{name}   {detail}")

        # 1. output contract
        r = recommend({"max_price": 1500000, "usage": ["family"]})
        check(
            "output has the contract columns",
            list(r.columns) == CONTRACT_COLS,
            list(r.columns),
        )
        check("scores sorted best first", r.score.is_monotonic_decreasing)
        check("top_n respected", len(recommend({}, top_n=3)) <= 3)
        big = recommend({}, top_n=1000)
        check(
            "max 2 per brand+model",
            big.groupby(["brand", "model"]).size().max() <= 2,
        )

        # 2. brand is a hard filter
        for b in ["Toyota", "Kia", "BMW"]:
            r = recommend({"brand": b}, top_n=20)
            check(
                f"brand={b}: not empty and only {b}",
                len(r) > 0 and (r.brand == b).all(),
                r.brand.unique().tolist() if len(r) else "empty",
            )
        r = recommend({"brand": "Toyota", "max_price": 1500000}, top_n=20)
        check(
            "Toyota under 1.5M: only Toyota, price <= 1.65M",
            len(r) > 0
            and (r.brand == "Toyota").all()
            and (r.price_egp <= 1650000).all(),
        )
        check(
            "BMW + Pickup -> empty",
            recommend({"brand": "BMW", "body_type": "Pickup"}).empty,
        )

        # 3. other hard filters still work (regression)
        r = recommend(
            {"body_type": "SUV", "min_seats": 5, "transmission": "Automatic"},
            top_n=50,
        )
        bt = by_id.loc[r.car_id, "body_type"]
        check(
            "SUV filter returns SUV only (not Crossover)",
            len(r) > 0 and (bt == "SUV").all(),
        )
        check("min_seats respected", (r.seats >= 5).all())
        check("transmission respected", (r.transmission == "Automatic").all())
        r = recommend(
            {"condition": "Used", "fuel_type": "Petrol", "min_price": 500000},
            top_n=50,
        )
        check(
            "condition/fuel/min_price respected",
            len(r) > 0
            and (r.condition == "Used").all()
            and (r.fuel_type == "Petrol").all()
            and (r.price_egp >= 500000).all(),
        )

        # 4. budget flex
        MAXP = 1000000
        r = recommend({"max_price": MAXP, "usage": ["budget"]}, top_n=1000)
        check("no car above +10%", (r.price_egp <= MAXP * 1.1).all())
        over_rows = r[r.price_egp > MAXP]
        check(
            "some over-budget cars exist in this sample (else change MAXP)",
            len(over_rows) > 0,
        )
        expected = ((r.price_egp - MAXP) / MAXP * 100).clip(lower=0)
        check(
            "over_budget_pct matches the price (within 0.1)",
            ((r.over_budget_pct - expected).abs() <= 0.1).all(),
        )
        check(
            "within-budget cars have over_budget_pct == 0",
            (r[r.price_egp <= MAXP].over_budget_pct == 0).all(),
        )
        r = recommend({"usage": ["budget"]}, top_n=1000)
        check(
            "no max_price -> over_budget_pct all 0",
            (r.over_budget_pct == 0).all(),
        )

        # 5. penalty applied exactly once
        req = {"max_price": MAXP, "usage": ["budget"]}
        with_pen = recommend(req, top_n=1000)
        original = R.OVER_BUDGET_PENALTY
        R.OVER_BUDGET_PENALTY = 0
        no_pen = recommend(req, top_n=1000)
        R.OVER_BUDGET_PENALTY = original
        m = with_pen.merge(
            no_pen[["car_id", "score"]],
            on="car_id",
            suffixes=("_pen", "_nopen"),
        )
        m = m[m.over_budget_pct > 0]
        diff = m.score_nopen - m.score_pen
        exp = m.over_budget_pct / 100 * original
        check(
            "penalty applied exactly once",
            len(m) > 0 and (diff - exp).abs().max() < 0.002,
            (
                f"max diff error = {(diff - exp).abs().max():.4f}"
                if len(m)
                else "no over-budget cars"
            ),
        )

        # 6. edge cases
        check("200k budget -> empty", recommend({"max_price": 200000}).empty)
        check(
            "empty requirements still return cars (chatbot must handle 'no info' itself)",
            len(recommend({})) > 0,
        )
        r = recommend({"fuel_type": "Electric", "usage": ["city"]})
        check(
            "EVs: not empty, no NaN scores",
            len(r) > 0 and r.score.notna().all(),
        )

        self.assertEqual(failures, [])


if __name__ == "__main__":
    unittest.main()
