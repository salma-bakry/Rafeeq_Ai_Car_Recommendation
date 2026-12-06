import pandas as pd

df = pd.read_csv("data/cars_clean.csv")

USAGE_WEIGHTS = {
    "family":      {"seats": 0.3, "trunk": 0.3, "airbags": 0.4},
    "city":        {"fuel_economy": 0.6, "price": 0.4},
    "highway":     {"horsepower": 0.4, "airbags": 0.3, "fuel_economy": 0.3},
    "budget":      {"price": 0.7, "fuel_economy": 0.3},
    "performance": {"horsepower": 0.7, "year": 0.3},
    "safety":      {"airbags": 0.7, "year": 0.3},
    "space":       {"trunk": 0.6, "seats": 0.4},
}
DEFAULT_USAGE = ["budget"]

BUDGET_FLEX = 0.10          # allow cars up to 10% above the stated max price
OVER_BUDGET_PENALTY = 1.5   # score lost per 100% over budget (so -0.15 at +10%)

# every request gets a little credit for newer, lower-mileage cars
BASE_QUALITY = {"year": 0.15, "mileage": 0.10}

COLUMN_FOR = {
    "price":        ("price_egp", False),
    "fuel_economy": ("fuel_consumption", False),
    "horsepower":   ("horsepower", True),
    "trunk":        ("trunk_capacity_l", True),
    "seats":        ("seats", True),
    "airbags":      ("airbags", True),
    "year":         ("year", True),
    "mileage":      ("mileage_km", False),
}


def filter_cars(cars, req):
    if req.get("max_price"):
        cars = cars[cars.price_egp <= req["max_price"] * (1 + BUDGET_FLEX)]
    if req.get("min_price"):
        cars = cars[cars.price_egp >= req["min_price"]]
    if req.get("min_seats"):
        cars = cars[cars.seats >= req["min_seats"]]
    for field in ["body_type", "transmission", "condition", "fuel_type", "brand"]:
        if req.get(field):
            cars = cars[cars[field] == req[field]]
    return cars


def combine_weights(usages):
    total = {}
    for u in usages:
        for criterion, w in USAGE_WEIGHTS[u].items():
            total[criterion] = total.get(criterion, 0) + w / len(usages)
    return total


def normalize(series, higher_is_better):
    lo, hi = series.min(), series.max()
    if hi == lo:
        return pd.Series(1.0, index=series.index)
    scaled = (series - lo) / (hi - lo)
    return scaled if higher_is_better else 1 - scaled


def recommend(req, top_n=5):
    cars = filter_cars(df, req)
    if cars.empty:
        return cars

    cars = cars.copy()
    usages = req.get("usage") or DEFAULT_USAGE
    weights = {k: v * 0.75 for k, v in combine_weights(usages).items()}
    for k, v in BASE_QUALITY.items():
        weights[k] = weights.get(k, 0) + v

    cars["score"] = 0.0
    for criterion, weight in weights.items():
        col, higher = COLUMN_FOR[criterion]
        if criterion == "fuel_economy":
            # EVs use kWh, not liters: full marks for EVs, score only the rest
            s = pd.Series(1.0, index=cars.index)
            fuel_cars = cars[~cars.is_ev]
            if len(fuel_cars):
                s[fuel_cars.index] = normalize(fuel_cars[col], higher)
        else:
            s = normalize(cars[col], higher)
        cars["score"] += weight * s

    # budget penalty: applied ONCE, after all criteria are scored
    cars["over_budget_pct"] = 0.0
    if req.get("max_price"):
        over = ((cars.price_egp - req["max_price"]) / req["max_price"]).clip(lower=0)
        cars["over_budget_pct"] = (over * 100).round(1)
        cars["score"] -= over * OVER_BUDGET_PENALTY

    cols = ["car_id", "brand", "model", "trim", "year", "condition",
            "price_egp", "over_budget_pct", "seats", "transmission",
            "fuel_type", "score"]
    ranked = cars.sort_values("score", ascending=False)
    ranked = ranked.groupby(["brand", "model"]).head(2)   # max 2 per model, for variety
    return ranked.head(top_n)[cols]