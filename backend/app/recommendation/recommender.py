"""The recommendation engine: filter the dataset, then score what is left.

Steps inside ``recommend``:

1. Hard filters (price, seats, body type, ...) remove cars that do not fit.
2. Each remaining car gets a score between 0 and 1 for every criterion
   (price, trunk, airbags, ...). The user's "usage" decides the weights.
3. A penalty is subtracted once for cars above the budget.
4. The best cars are returned, at most two per model for variety.

There are no LLM calls here: plain pandas, instant and testable.
"""

import pandas as pd

from app.catalog import dataset

# Weight of each criterion for each kind of usage.
USAGE_WEIGHTS = {
    "family": {"seats": 0.3, "trunk": 0.3, "airbags": 0.4},
    "city": {"fuel_economy": 0.6, "price": 0.4},
    "highway": {"horsepower": 0.4, "airbags": 0.3, "fuel_economy": 0.3},
    "budget": {"price": 0.7, "fuel_economy": 0.3},
    "performance": {"horsepower": 0.7, "year": 0.3},
    "safety": {"airbags": 0.7, "year": 0.3},
    "space": {"trunk": 0.6, "seats": 0.4},
}
DEFAULT_USAGE = ["budget"]

# Allow cars up to 10% above the stated max price.
BUDGET_FLEX = 0.10
# Score lost per 100% over budget (so -0.15 at +10%).
OVER_BUDGET_PENALTY = 1.5

# Every request gets a little credit for newer, lower-mileage cars.
BASE_QUALITY = {"year": 0.15, "mileage": 0.10}

# criterion -> (dataset column, True when a higher value is better)
COLUMN_FOR = {
    "price": ("price_egp", False),
    "fuel_economy": ("fuel_consumption", False),
    "horsepower": ("horsepower", True),
    "trunk": ("trunk_capacity_l", True),
    "seats": ("seats", True),
    "airbags": ("airbags", True),
    "year": ("year", True),
    "mileage": ("mileage_km", False),
}

RESULT_COLUMNS = [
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


def filter_cars(cars: pd.DataFrame, requirements: dict) -> pd.DataFrame:
    """Applies the hard filters of a requirements dictionary.

    Args:
        cars: The cars to filter.
        requirements: The user's requirements. Empty fields are ignored.

    Returns:
        The cars that satisfy every filter.
    """
    if requirements.get("max_price"):
        limit = requirements["max_price"] * (1 + BUDGET_FLEX)
        cars = cars[cars.price_egp <= limit]
    if requirements.get("min_price"):
        cars = cars[cars.price_egp >= requirements["min_price"]]
    if requirements.get("min_seats"):
        cars = cars[cars.seats >= requirements["min_seats"]]
    for field in [
        "body_type",
        "transmission",
        "condition",
        "fuel_type",
        "brand",
    ]:
        if requirements.get(field):
            cars = cars[cars[field] == requirements[field]]
    return cars


def combine_weights(usages: list[str]) -> dict[str, float]:
    """Merges the weights of several usages into one set of weights.

    Args:
        usages: Usage names, for example ``["family", "city"]``.

    Returns:
        Criterion name -> weight, with each usage counting equally.
    """
    total = {}
    for usage in usages:
        for criterion, weight in USAGE_WEIGHTS[usage].items():
            total[criterion] = total.get(criterion, 0) + weight / len(usages)
    return total


def normalize(series: pd.Series, higher_is_better: bool) -> pd.Series:
    """Scales a column to the range 0..1, where 1 is always the best.

    Args:
        series: The values of one column.
        higher_is_better: False for columns such as price.

    Returns:
        The scaled values. When every value is equal, all of them get 1.
    """
    low, high = series.min(), series.max()
    if high == low:
        return pd.Series(1.0, index=series.index)
    scaled = (series - low) / (high - low)
    return scaled if higher_is_better else 1 - scaled


def recommend(requirements: dict, top_n: int = 5) -> pd.DataFrame:
    """Ranks the dataset for a set of requirements.

    Args:
        requirements: The user's requirements (see
            ``app/nlu/requirements.py``).
        top_n: How many cars to return at most.

    Returns:
        A DataFrame with the columns in ``RESULT_COLUMNS``, best car first.
        It is empty when no car passes the filters.
    """
    cars = filter_cars(dataset.CARS, requirements)
    if cars.empty:
        return cars

    cars = cars.copy()
    usages = requirements.get("usage") or DEFAULT_USAGE
    weights = {k: v * 0.75 for k, v in combine_weights(usages).items()}
    for criterion, weight in BASE_QUALITY.items():
        weights[criterion] = weights.get(criterion, 0) + weight

    cars["score"] = 0.0
    for criterion, weight in weights.items():
        column, higher = COLUMN_FOR[criterion]
        if criterion == "fuel_economy":
            # EVs use kWh, not liters: full marks for EVs, score only the
            # rest.
            scores = pd.Series(1.0, index=cars.index)
            fuel_cars = cars[~cars.is_ev]
            if len(fuel_cars):
                scores[fuel_cars.index] = normalize(fuel_cars[column], higher)
        else:
            scores = normalize(cars[column], higher)
        cars["score"] += weight * scores

    # Budget penalty: applied ONCE, after all criteria are scored.
    cars["over_budget_pct"] = 0.0
    if requirements.get("max_price"):
        max_price = requirements["max_price"]
        over = ((cars.price_egp - max_price) / max_price).clip(lower=0)
        cars["over_budget_pct"] = (over * 100).round(1)
        cars["score"] -= over * OVER_BUDGET_PENALTY

    ranked = cars.sort_values("score", ascending=False)
    # Max 2 per model, for variety.
    ranked = ranked.groupby(["brand", "model"]).head(2)
    return ranked.head(top_n)[RESULT_COLUMNS]
