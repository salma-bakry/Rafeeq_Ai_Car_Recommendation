"""Builds the "facts": the ONLY information the explanation LLM will see.

Everything the chatbot may say about the recommended cars is in the
dictionary this module returns. Anything decided by arithmetic or comparison
is decided HERE, in Python, so the LLM only has to put it into words:

* which cars are over budget, and by how much ("over_budget_pct")
* whether the +10% flexibility must be mentioned ("budget_note")
* comparisons between the shown cars ("highlights")
* the right unit for fuel consumption (L/100km or kWh/100km)

Rule from the project owner: the +10% is mentioned ONLY when a shown car is
over budget. So a car within budget has no "over_budget_pct" key, and with
no car over budget there is no "budget_note" at all. The LLM cannot mention
what it was never given.

No LLM calls here.
"""

from app.catalog import retrieval
from app.recommendation import recommender

# (best name, worst name, field, direction of "best")
_HIGHLIGHT_RULES = [
    ("lowest_price", "highest_price", "price_egp", "min"),
    ("largest_trunk", "smallest_trunk", "trunk_capacity_l", "max"),
    ("most_airbags", "fewest_airbags", "airbags", "max"),
    ("most_powerful", "least_powerful", "horsepower", "max"),
    ("newest", "oldest", "year", "max"),
    ("most_seats", "fewest_seats", "seats", "max"),
    (
        "lowest_fuel_consumption",
        "highest_fuel_consumption",
        "fuel_consumption",
        "min",
    ),  # not EVs
    ("lowest_mileage", "highest_mileage", "mileage_km", "min"),  # used only
]


def compute_highlights(cars):
    """Marks the best and the worst car of the group in each field.

    Adds to each car a ``highlights`` list (it is the BEST of the shown cars in
    some field) and a ``lowlights`` list (it is the WORST). Needs at least two
    cars. A field where every car has the same value gives neither. Ties give
    the label to every tied car, unless more than half of the cars share that
    value (then it does not tell the cars apart).

    Args:
        cars: Car dicts as built by ``build_facts``. Modified in place.

    Returns:
        The same list, for convenience.
    """
    if len(cars) < 2:
        return cars
    for best_name, worst_name, field, direction in _HIGHLIGHT_RULES:
        candidates = [c for c in cars if c.get(field) is not None]
        if field == "fuel_consumption":
            candidates = [
                c for c in candidates if not c.get("is_ev")
            ]  # kWh and liters differ
        if field == "mileage_km":
            candidates = [c for c in candidates if c.get("condition") == "Used"]
        if len(candidates) < 2:
            continue
        values = [c[field] for c in candidates]
        if min(values) == max(values):
            continue
        best = min(values) if direction == "min" else max(values)
        worst = max(values) if direction == "min" else min(values)
        # a value shared by MORE THAN HALF of the cars says nothing
        # about those cars: the
        # information is in the minority ("4 of 5 have 6 airbags" ->
        # only the 5th stands out)
        label_best = values.count(best) <= len(values) / 2
        label_worst = values.count(worst) <= len(values) / 2
        for c in candidates:
            if c[field] == best and label_best:
                c.setdefault("highlights", []).append(best_name)
            elif c[field] == worst and label_worst:
                c.setdefault("lowlights", []).append(worst_name)
    return cars


def build_facts(requirements, results):
    """Builds the facts dictionary for a list of recommended cars.

    Args:
        requirements: The requirements dictionary the search used.
        results: The DataFrame returned by ``recommender.recommend``. It needs
            ``car_id``; ``over_budget_pct`` is used when present.

    Returns:
        A dict with ``requirements`` (only the filled fields), ``cars`` (one
        dict per car, with highlights) and, when some car is over budget,
        ``budget_note``.
    """
    requirements = requirements or {}
    facts = {
        "requirements": {
            k: v for k, v in requirements.items() if v not in (None, [], "")
        },
        "cars": [],
    }
    if results is None or len(results) == 0:
        return facts

    over = (
        dict(zip(results.car_id, results.over_budget_pct))
        if "over_budget_pct" in results.columns
        else {}
    )

    for position, row in enumerate(
        retrieval.get_rows(results.car_id.tolist()), start=1
    ):
        car = {
            "position": position,
            "car_id": row["car_id"],
            "name": f"{row['brand']} {row['model']} {row['trim']}",
            "year": row["year"],
            "condition": row["condition"],
            "price_egp": row["price_egp"],
            "body_type": row["body_type"],
            "seats": row["seats"],
            "transmission": row["transmission"],
            "fuel_type": row["fuel_type"],
            "is_ev": row["is_ev"],
            "horsepower": row["horsepower"],
            "trunk_capacity_l": row["trunk_capacity_l"],
            "airbags": row["airbags"],
            "fuel_consumption": row["fuel_consumption"],
            "fuel_consumption_unit": row["fuel_consumption_unit"],
        }
        if row["engine_cc"] is not None:
            car["engine_cc"] = row["engine_cc"]
        if row["condition"] == "Used":
            car["mileage_km"] = row["mileage_km"]
        pct = over.get(row["car_id"], 0)
        if pct and pct > 0:
            car["over_budget_pct"] = round(float(pct), 1)
        facts["cars"].append(car)

    compute_highlights(facts["cars"])

    flagged = [c["position"] for c in facts["cars"] if "over_budget_pct" in c]
    if flagged:
        facts["budget_note"] = {
            "max_price": requirements.get("max_price"),
            "flex_percent": round(recommender.BUDGET_FLEX * 100),
            "positions_over_budget": flagged,
        }
    return facts


def facts_numbers(facts):
    """Collects every number that appears in the facts.

    Args:
        facts: A facts dictionary, or any part of one.

    Returns:
        A set of floats. A reply may only use these numbers. The internal
        ``car_id`` values are skipped because they are never shown.
    """
    found = set()

    def walk(value, key=None):
        if key == "car_id":
            return  # an internal id, never shown to the user
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, (int, float)):
            found.add(float(value))
        elif isinstance(value, dict):
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, (list, tuple)):
            for v in value:
                walk(v, key)

    walk(facts)
    return found
