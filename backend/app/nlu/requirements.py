"""The "requirements" dictionary: the contract between chat and ranking.

A requirements dictionary describes what the user wants::

    {
        "max_price": 1500000, "min_price": None, "min_seats": 5,
        "brand": None, "body_type": "SUV", "transmission": None,
        "condition": None, "fuel_type": None, "usage": ["family"],
    }

Whatever the LLM returns is passed through ``normalize_requirements`` so
the recommender only ever sees values that exist in the dataset.
"""

from typing import Any

# The only values the recommender understands. They must match the dataset
# exactly.
BRANDS = [
    "Suzuki",
    "Kia",
    "Hyundai",
    "Toyota",
    "Nissan",
    "Chevrolet",
    "Renault",
    "Skoda",
    "MG",
    "Chery",
    "BYD",
    "Geely",
    "Haval",
    "Jetour",
    "Peugeot",
    "Mitsubishi",
    "Changan",
    "Jaecoo",
    "DFSK",
    "Lada",
    "Fiat",
    "Ford",
    "Volkswagen",
    "BMW",
    "Audi",
    "Mercedes-Benz",
]

ALLOWED_VALUES = {
    "brand": BRANDS,
    "body_type": ["Sedan", "SUV", "Hatchback", "Crossover", "MPV", "Pickup"],
    "transmission": ["Automatic", "Manual"],
    "condition": ["New", "Used"],
    "fuel_type": ["Petrol", "Diesel", "Hybrid", "Electric", "Plug-in Hybrid"],
}
USAGES = [
    "family",
    "city",
    "highway",
    "budget",
    "performance",
    "safety",
    "space",
]
NUMERIC_FIELDS = ["max_price", "min_price", "min_seats"]


def get_empty_requirements() -> dict[str, Any]:
    """Returns empty requirements using the project's agreed JSON schema."""
    return {
        "max_price": None,
        "min_price": None,
        "min_seats": None,
        "brand": None,
        "body_type": None,
        "transmission": None,
        "condition": None,
        "fuel_type": None,
        "usage": [],
    }


def normalize_requirements(extracted: dict[str, Any]) -> dict[str, Any]:
    """Forces every value into the exact format the dataset uses.

    Anything the recommender would not understand becomes None, or is
    dropped from the usage list.

    Args:
        extracted: Raw requirements, usually parsed from an LLM answer.

    Returns:
        A complete requirements dictionary with clean values.
    """
    out = get_empty_requirements()

    for field in NUMERIC_FIELDS:
        try:
            value = float(extracted.get(field))
        except (TypeError, ValueError):
            value = None
        out[field] = int(value) if value and value > 0 else None

    for field, allowed in ALLOWED_VALUES.items():
        value = extracted.get(field)
        if isinstance(value, str):
            lookup = {a.lower(): a for a in allowed}
            out[field] = lookup.get(value.strip().lower())

    usage = extracted.get("usage") or []
    cleaned = []
    for item in usage:
        item = str(item).strip().lower()
        if item in USAGES and item not in cleaned:
            cleaned.append(item)
    out["usage"] = cleaned

    return out
