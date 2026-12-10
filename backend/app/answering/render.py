"""Writes the structure of a reply in Python, with no LLM involved.

The layout of one reply::

    intro          "I found 5 cars that match your request."
    for each car:
        header     "1. Name (year, condition) - price"
        spec line  seats, transmission, fuel, trunk, airbags, consumption
        over-budget line   ONLY for a car that really is over budget
        why        the short text the LLM wrote for this car (optional)
    at a glance    which car is best at what, computed from the data
    closing question

Layout, units, Arabic labels and every number come from the facts, so a
reply without any LLM text is still complete and correct. The LLM only adds
the "why" paragraphs.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

_ORDER = [
    "lowest_price",
    "largest_trunk",
    "most_airbags",
    "most_powerful",
    "newest",
    "most_seats",
    "lowest_fuel_consumption",
    "lowest_mileage",
]

# highlight -> (car field, how to write the value in English, how to write it
# in Arabic)
_GLANCE = {
    "lowest_price": ("price_egp", "{v:,} EGP", "{v:,} جنيه"),
    "largest_trunk": ("trunk_capacity_l", "{v} L", "{v} لتر"),
    "most_airbags": ("airbags", "{v} airbags", "{v} وسايد هوائية"),
    "most_powerful": ("horsepower", "{v} hp", "{v} حصان"),
    "newest": ("year", "{v}", "{v}"),
    "most_seats": ("seats", "{v} seats", "{v} مقاعد"),
    "lowest_fuel_consumption": (
        "fuel_consumption",
        "{v:g} L/100km",
        "{v:g} لتر/100 كم",
    ),
    "lowest_mileage": ("mileage_km", "{v:,} km", "{v:,} كم"),
}

_LABEL = {
    "en": {
        "lowest_price": "Lowest price",
        "largest_trunk": "Largest trunk",
        "most_airbags": "Most airbags",
        "most_powerful": "Most powerful",
        "newest": "Newest",
        "most_seats": "Most seats",
        "lowest_fuel_consumption": "Lowest fuel consumption",
        "lowest_mileage": "Lowest mileage",
    },
    "ar": {
        "lowest_price": "أقل سعر",
        "largest_trunk": "أكبر شنطة",
        "most_airbags": "أكتر وسايد هوائية",
        "most_powerful": "أقوى موتور",
        "newest": "الأحدث",
        "most_seats": "أكتر مقاعد",
        "lowest_fuel_consumption": "أقل استهلاك للوقود",
        "lowest_mileage": "أقل ممشى",
    },
}

_AR = {
    "condition": {"New": "جديدة", "Used": "مستعملة"},
    "transmission": {"Automatic": "أوتوماتيك", "Manual": "مانيوال"},
    "fuel_type": {
        "Petrol": "بنزين",
        "Diesel": "ديزل",
        "Hybrid": "هايبرد",
        "Electric": "كهرباء",
        "Plug-in Hybrid": "بلج إن هايبرد",
    },
    "unit": {"L/100km": "لتر/100 كم", "kWh/100km": "كيلوواط ساعة/100 كم"},
}


def format_positions(positions, ar):
    """Writes car positions as text, in English or Arabic.

    Args:
        positions: Car positions, for example ``[1, 2]``.
        ar: True for Arabic.

    Returns:
        For example ``"cars 1 and 2"`` or ``"العربيات 1 و2"``.
    """
    if ar:
        if len(positions) == 1:
            return f"العربية رقم {positions[0]}"
        return "العربيات " + " و".join(str(p) for p in positions)
    if len(positions) == 1:
        return f"car {positions[0]}"
    return (
        "cars "
        + ", ".join(str(p) for p in positions[:-1])
        + f" and {positions[-1]}"
    )


def _intro(n, ar):
    """Returns the first sentence of the reply."""
    if ar:
        if n == 1:
            return "لقيت عربية واحدة بس تناسب طلبك:"
        if n == 2:
            return "لقيت عربيتين بس تناسبوا طلبك:"
        return f"لقيت {n} عربيات مناسبة لطلبك:"
    if n < 3:
        return (
            f"Only {n} car matches your requirements:"
            if n == 1
            else f"Only {n} cars match your requirements:"
        )
    return f"I found {n} cars that match your request:"


def _header(car, ar):
    """Returns the title line of one car: number, name, year, price."""
    if ar:
        return (
            f"{car['position']}. {car['name']} ({car['year']}، {_AR['condition'][car['condition']]})"
            f" - {car['price_egp']:,} جنيه"
        )
    return f"{car['position']}. {car['name']} ({car['year']}, {car['condition']}) - {car['price_egp']:,} EGP"


def _specs(car, ar):
    """Returns the specification line of one car."""
    if ar:
        text = (
            f"{car['seats']} مقاعد، {_AR['transmission'][car['transmission']]}، "
            f"{_AR['fuel_type'][car['fuel_type']]}، شنطة {car['trunk_capacity_l']} لتر، "
            f"{car['airbags']} وسايد هوائية، "
            f"{car['fuel_consumption']:g} {_AR['unit'][car['fuel_consumption_unit']]}"
        )
        return text + (
            f"، {car['mileage_km']:,} كم" if "mileage_km" in car else ""
        )
    text = (
        f"{car['seats']} seats, {car['transmission']}, {car['fuel_type']}, "
        f"trunk {car['trunk_capacity_l']} L, {car['airbags']} airbags, "
        f"{car['fuel_consumption']:g} {car['fuel_consumption_unit']}"
    )
    return text + (f", {car['mileage_km']:,} km" if "mileage_km" in car else "")


def _over_budget(car, note, ar):
    """Returns the sentence that explains a car is over budget."""
    pct, top, flex = (
        car["over_budget_pct"],
        note["max_price"],
        note["flex_percent"],
    )
    if ar:
        return (
            f"فوق الميزانية: أعلى من ميزانيتك ({top:,} جنيه) بنسبة {pct:g}%، "
            f"وبقبل عربيات لحد {flex}% فوق الميزانية."
        )
    return (
        f"Over budget: {pct:g}% above your budget of {top:,} EGP. "
        f"I include cars up to {flex}% above the budget."
    )


def _glance(cars, ar):
    """Returns the 'At a glance' lines: the best car for each field."""
    lines = []
    for key in _ORDER:
        winners = [c for c in cars if key in c.get("highlights", [])]
        if not winners:
            continue
        field, en_fmt, ar_fmt = _GLANCE[key]
        value = (ar_fmt if ar else en_fmt).format(v=winners[0][field])
        label = _LABEL["ar" if ar else "en"][key]
        lines.append(
            f"- {label}: {format_positions([c['position'] for c in winners], ar)} ({value})"
        )
    if not lines:
        return []
    return ["بنظرة سريعة:" if ar else "At a glance:"] + lines


def _no_match(facts, ar):
    """Returns the reply used when no car matches."""
    max_price = facts.get("requirements", {}).get("max_price")
    if ar:
        budget = f" (الميزانية لحد {max_price:,} جنيه)" if max_price else ""
        return (
            f"ملقيتش عربية تطابق طلبك{budget}. جرّب ميزانية أعلى أو شروط أقل."
        )
    budget = f" (budget up to {max_price:,} EGP)" if max_price else ""
    return (
        f"I couldn't find any car that matches your requirements{budget}. "
        f"Try a higher budget or fewer filters."
    )


def render_reply(facts, whys=None, language="en", intro=None, closing=None):
    """Builds the complete reply text.

    Args:
        facts: A facts dictionary from ``facts.build_facts``.
        whys: ``{position: text}``, the short LLM texts that passed the checks.
            May be empty.
        language: ``"en"`` or ``"ar"``.
        intro: Replaces the default first sentence (used by the comparison).
        closing: Replaces the default closing question.

    Returns:
        The reply, with blocks separated by blank lines.
    """
    ar = language == "ar"
    cars = facts.get("cars", [])
    if not cars:
        return _no_match(facts, ar)

    whys = whys or {}
    note = facts.get("budget_note")
    blocks = [intro or _intro(len(cars), ar)]
    for car in cars:
        lines = [_header(car, ar), _specs(car, ar)]
        if note and "over_budget_pct" in car:
            lines.append(_over_budget(car, note, ar))
        if whys.get(car["position"]):
            lines.append(whys[car["position"]])
        blocks.append("\n".join(lines))

    glance = _glance(cars, ar) if len(cars) >= 2 else []
    if glance:
        blocks.append("\n".join(glance))
    blocks.append(
        closing
        or (
            "تحب أضيّق الاختيارات حسب الميزانية أو الماركة أو نوع العربية؟"
            if ar
            else "Would you like me to narrow these down by budget, brand, or body type?"
        )
    )
    return "\n\n".join(blocks)
