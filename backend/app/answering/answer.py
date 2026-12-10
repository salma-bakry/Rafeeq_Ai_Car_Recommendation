"""Answers for messages that are not a new search.

Public functions:
    answer_question(message, state, language): a factual question about one
        car ("What is the trunk size of the Tucson?") or about the shown
        cars as a group ("Which one is the cheapest?").
    compare_reply(message, state, language): side by side comparison of
        shown cars (Python only).

Factual questions: retrieval finds the rows (``retrieval.py``), ONE LLM
call writes a friendly answer from them, the same checks as the
recommendations are applied (numbers, other cars, claims, language), and a
plain Python answer is used when the API fails or a check fails. A
next-step offer is added by Python. A question the data cannot answer gets
a fixed message, never free text.

Group questions and comparisons are computed in Python: 0 LLM calls.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

import json
import re

from app.answering import facts as facts_lib
from app.answering import grounding
from app.answering import render
from app.answering import replies
from app.catalog import dataset
from app.catalog import retrieval
from app.llm import safe_call
from app.recommendation import recommender

MAX_ANSWER_CHARS = 500

# --------------------------------------------------------------------------
# Which field is the user asking about?
# --------------------------------------------------------------------------

_FIELD_PATTERNS = [
    (key, re.compile(grounding.light_normalize(pattern)))
    for key, pattern in [
        (
            "fuel_consumption",
            r"consumption|fuel economy|economical|mpg|استهلاك|بيستهلك|بتستهلك|تستهلك|صرف",
        ),
        ("trunk_capacity_l", r"trunk|boot|cargo|luggage|شنطة|صندوق|شنط"),
        ("airbags", r"airbag|وسايد|وسائد|وسادة"),
        ("horsepower", r"horsepower|\bhp\b|\bpower\b|حصان|قوة"),
        ("seats", r"\bseats?\b|seater|مقعد|مقاعد|كراسي|كرسي|ركاب"),
        (
            "transmission",
            r"transmission|gearbox|automatic|manual|ناقل|فتيس|اوتوماتيك|مانيوال",
        ),
        (
            "fuel_type",
            r"fuel type|what fuel|diesel|petrol|gasoline|electric|hybrid|نوع الوقود|بنزين|ديزل|كهرب|هايبرد",
        ),
        ("mileage_km", r"mileage|odometer|ممشى|عداد|كيلومتر"),
        ("year", r"\byear\b|model year|موديل|سنة الصنع"),
        ("condition", r"\bnew\b|\bused\b|condition|جديدة|مستعمل|زيرو"),
        (
            "body_type",
            r"body type|\bsuv\b|sedan|hatchback|crossover|pickup|\bmpv\b|نوع الجسم|شكل",
        ),
        ("engine_cc", r"engine|\bcc\b|displacement|محرك|موتور|سي سي"),
        ("price_egp", r"price|cost|how much|سعر|بكام|ثمن|تكلف"),
    ]
]
# things the data has nothing about. The word "cost" in "maintenance cost"
# must not become the price.
_UNSUPPORTED = re.compile(
    grounding.light_normalize(
        r"maintenance|maintain|reliab|resale|re-sale|spare parts?|warrant|insurance|depreciat|crash[- ]?test|"
        r"safety rating|ncap|top speed|acceleration|\bcolou?rs?\b|sunroof|"
        r"صيانة|ضمان|قطع غيار|إعادة بيع|اعادة بيع|ريسيل|تأمين|اهلاك|إهلاك|موثوقية|تسارع|أقصى سرعة|اقصى سرعة|لون|ألوان|الوان"
    )
)
_OVERVIEW_FIELDS = [
    "price_egp",
    "seats",
    "trunk_capacity_l",
    "body_type",
    "fuel_type",
]
_NUMERIC = {
    "price_egp",
    "year",
    "mileage_km",
    "seats",
    "engine_cc",
    "horsepower",
    "trunk_capacity_l",
    "airbags",
    "fuel_consumption",
}


def detect_fields(message):
    """Finds which dataset fields a question is about.

    Args:
        message: What the user typed.

    Returns:
        Field names such as ``"price_egp"`` or ``"trunk_capacity_l"``.
    """
    text = grounding.light_normalize(message)
    return [key for key, pattern in _FIELD_PATTERNS if pattern.search(text)]


# --------------------------------------------------------------------------
# Writing values and sentences in Python
# --------------------------------------------------------------------------

_AR_VALUE = {
    "condition": {"New": "جديدة", "Used": "مستعملة"},
    "transmission": {"Automatic": "أوتوماتيك", "Manual": "مانيوال"},
    "fuel_type": {
        "Petrol": "بنزين",
        "Diesel": "ديزل",
        "Hybrid": "هايبرد",
        "Electric": "كهرباء",
        "Plug-in Hybrid": "بلج إن هايبرد",
    },
    "body_type": {
        "SUV": "SUV",
        "Sedan": "سيدان",
        "Hatchback": "هاتشباك",
        "Crossover": "كروس أوفر",
        "Pickup": "بيك أب",
        "MPV": "MPV",
    },
    "unit": {"L/100km": "لتر/100 كم", "kWh/100km": "كيلوواط ساعة/100 كم"},
}


def _fmt(field, value, ar, unit=None):
    """Writes one value with its unit, in English or Arabic."""
    if field == "price_egp":
        return f"{value:,} جنيه" if ar else f"{value:,} EGP"
    if field == "mileage_km":
        return f"{value:,} كم" if ar else f"{value:,} km"
    if field == "engine_cc":
        return f"{value:,} سي سي" if ar else f"{value:,} cc"
    if field == "seats":
        return f"{value} مقاعد" if ar else f"{value} seats"
    if field == "horsepower":
        return f"{value} حصان" if ar else f"{value} hp"
    if field == "trunk_capacity_l":
        return f"{value} لتر" if ar else f"{value} L"
    if field == "airbags":
        return f"{value} وسايد هوائية" if ar else f"{value} airbags"
    if field == "fuel_consumption":
        return (
            f"{value:g} {_AR_VALUE['unit'][unit]}"
            if ar
            else f"{value:g} {unit}"
        )
    if field == "year":
        return str(value)
    return _AR_VALUE[field][value] if ar else str(value)


_LABEL = {
    "en": {
        "price_egp": "price",
        "year": "model year",
        "condition": "condition",
        "mileage_km": "mileage",
        "seats": "seating",
        "body_type": "body type",
        "transmission": "transmission",
        "fuel_type": "fuel type",
        "engine_cc": "engine size",
        "horsepower": "horsepower",
        "trunk_capacity_l": "trunk capacity",
        "airbags": "airbags",
        "fuel_consumption": "fuel consumption",
    },
    "ar": {
        "price_egp": "السعر",
        "year": "الموديل",
        "condition": "الحالة",
        "mileage_km": "الممشى",
        "seats": "المقاعد",
        "body_type": "نوع الجسم",
        "transmission": "ناقل الحركة",
        "fuel_type": "نوع الوقود",
        "engine_cc": "سعة المحرك",
        "horsepower": "القوة",
        "trunk_capacity_l": "سعة الشنطة",
        "airbags": "الوسايد الهوائية",
        "fuel_consumption": "استهلاك الوقود",
    },
}
# natural single-value sentences
_SINGLE_EN = {
    "price_egp": "The {car} costs {v}.",
    "year": "The {car} is a {v} model.",
    "condition": "The {car} is {v}.",
    "mileage_km": "The {car} has {v} on the odometer.",
    "seats": "The {car} has {v}.",
    "body_type": "The {car} is a {v}.",
    "transmission": "The {car} has a {v} transmission.",
    "fuel_type": "The {car} runs on {v}.",
    "engine_cc": "The {car} has a {v} engine.",
    "horsepower": "The {car} has {v}.",
    "trunk_capacity_l": "The {car} has a trunk capacity of {v}.",
    "airbags": "The {car} has {v}.",
    "fuel_consumption": "The {car} uses {v}.",
}
_SINGLE_AR = {
    "price_egp": "{car} سعرها {v}.",
    "year": "{car} موديل {v}.",
    "condition": "{car} {v}.",
    "mileage_km": "{car} ماشية {v}.",
    "seats": "{car} فيها {v}.",
    "body_type": "{car} نوعها {v}.",
    "transmission": "{car} ناقل الحركة فيها {v}.",
    "fuel_type": "{car} بتشتغل {v}.",
    "engine_cc": "{car} موتورها {v}.",
    "horsepower": "{car} قوتها {v}.",
    "trunk_capacity_l": "{car} شنطتها سعتها {v}.",
    "airbags": "{car} فيها {v}.",
    "fuel_consumption": "{car} بتستهلك {v}.",
}


def _distinct(rows, field):
    """Returns the sorted distinct values of a field across rows."""
    if field == "fuel_consumption":
        return sorted(
            {
                (r[field], r["fuel_consumption_unit"])
                for r in rows
                if r[field] is not None
            }
        )
    return sorted({r[field] for r in rows if r.get(field) is not None})


def _field_sentence(car, rows, field, ar):
    """Writes one sentence about one field of one car."""
    values = _distinct(rows, field)
    label = _LABEL["ar" if ar else "en"][field]
    if not values:
        return (
            f"معنديش {label} لـ {car}."
            if ar
            else f"I don't have the {label} for the {car}."
        )

    def fmt(v):
        return (
            _fmt(field, v[0], ar, v[1])
            if field == "fuel_consumption"
            else _fmt(field, v, ar)
        )

    if len(values) == 1:
        return (_SINGLE_AR if ar else _SINGLE_EN)[field].format(
            car=car, v=fmt(values[0])
        )
    same_unit = field != "fuel_consumption" or len({u for _, u in values}) == 1
    if field in _NUMERIC and same_unit:
        lo, hi = fmt(values[0]), fmt(values[-1])
        if ar:
            return f"{label} {car} بتتراوح من {lo} لحد {hi} حسب الفئة."
        return f"The {label} of the {car} ranges from {lo} to {hi}, depending on the version."
    listed = (" و" if ar else ", ").join(fmt(v) for v in values)
    if ar:
        return f"{label} {car} بتختلف حسب الفئة: {listed}."
    return f"The {label} of the {car} depends on the version: {listed}."


def _python_answer(message, groups, ar):
    """Writes the whole answer in Python (no LLM)."""
    fields = detect_fields(message)
    sentences = []
    for group in groups:
        car = group["label"]
        if fields:
            sentences += [
                _field_sentence(car, group["rows"], f, ar) for f in fields
            ]
        else:
            head = (
                f"دي المعلومات اللي عندي عن {car}:"
                if ar
                else f"Here is what I have about the {car}:"
            )
            sentences += [head] + [
                _field_sentence(car, group["rows"], f, ar)
                for f in _OVERVIEW_FIELDS
            ]
    return " ".join(sentences)


# --------------------------------------------------------------------------
# The LLM answer (one call) and its checks
# --------------------------------------------------------------------------

_FACT_FIELDS = [
    "price_egp",
    "year",
    "condition",
    "mileage_km",
    "seats",
    "body_type",
    "transmission",
    "fuel_type",
    "engine_cc",
    "horsepower",
    "trunk_capacity_l",
    "airbags",
    "fuel_consumption",
]


def _group_facts(group):
    """Builds the facts of one car group for the prompt.

    Fields that are the same in every version are listed once; fields that
    differ are listed per version.
    """
    rows = group["rows"]
    same, differs = {}, []
    for field in _FACT_FIELDS:
        values = _distinct(rows, field)
        if len(values) == 1:
            same[field] = (
                values[0][0] if field == "fuel_consumption" else values[0]
            )
            if field == "fuel_consumption":
                same["fuel_consumption_unit"] = values[0][1]
    varying = [f for f in _FACT_FIELDS if len(_distinct(rows, f)) > 1]
    for row in rows:
        item = {"version": f"{row['trim']} {row['year']} {row['condition']}"}
        for field in varying:
            if row.get(field) is not None:
                item[field] = row[field]
                if field == "fuel_consumption":
                    item["fuel_consumption_unit"] = row["fuel_consumption_unit"]
        differs.append(item)
    facts = {
        "car": group["label"],
        "versions": len(rows),
        "same_in_all_versions": same,
    }
    if varying:
        facts["differs_by_version"] = differs
    return facts


def build_prompt(message, groups, language="en"):
    """Builds the question-answering prompt.

    Args:
        message: The user's question.
        groups: Car groups from ``retrieval.resolve_cars``.
        language: ``"en"`` or ``"ar"``.

    Returns:
        The prompt text.
    """
    if language == "ar":
        language_rule = (
            "Arabic: simple, friendly Egyptian-style Arabic. Use no English words: write "
            "fuel types, gearboxes and car types in Arabic. Only the car name may stay in "
            "Latin letters. Normal digits 0-9."
        )
    else:
        language_rule = "English."
    facts = [_group_facts(g) for g in groups]
    return f"""
You are the friendly assistant of a car recommendation chatbot for the Egyptian market.
Answer the user's question using ONLY the FACTS.
Return ONLY a JSON object: {{"answerable": true or false, "reply": "<text>"}}

LANGUAGE: {language_rule}
TONE: warm and natural, like a helpful friend. 1 to 3 short sentences, no lists.

QUESTION: {message}

FACTS (the only information you may use):
{json.dumps(facts, ensure_ascii=False)}

The user may point at a car by its position ("the second one", "the first one") or by its name.
The cars in the FACTS are the ones the user means: do not ask which car they mean.

RULES
1. If the question asks for something that is not in the FACTS (for example reliability, maintenance
   cost, resale value, spare parts, warranty, safety ratings, top speed, acceleration, colors, or any
   detail that is not listed), set "answerable" to false and "reply" to "".
2. Start by saying which car you understood, using its name.
3. Fields in "same_in_all_versions" are the same for every version of the car. Fields in
   "differs_by_version" change with the version: say so and give the range or the versions briefly.
   Never pick just one value for them.
4. Copy numbers exactly (no rounding). Prices are in EGP. Use the unit given for fuel consumption.
5. Mention only the cars in the FACTS and do not compare them with other cars.
6. Do not offer next steps and do not ask questions: they are added separately.
7. Never write field names or underscores. Plain text only.
"""


def _parse(raw):
    """Reads the LLM answer.

    Returns:
        ``{"answerable": bool, "reply": str}``, or None if the answer is not
        valid.
    """
    if not raw:
        return None
    text = re.sub(
        r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE
    ).strip()
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict) or not isinstance(
        data.get("answerable"), bool
    ):
        return None
    reply = data.get("reply")
    if data["answerable"] and not (isinstance(reply, str) and reply.strip()):
        return None
    return {"answerable": data["answerable"], "reply": (reply or "").strip()}


def _allowed_numbers(groups, fields):
    """Returns the numbers the answer may contain.

    These are the values of the fields the user asked about (all fields when
    none was recognised), the model years (they identify versions) and the
    counts of versions. Numbers of OTHER fields are not allowed: "5 airbags"
    must fail when 5 is the seat count.
    """
    allowed = {float(len(groups))}
    wanted = set(fields) & set(_FACT_FIELDS) or set(_FACT_FIELDS)
    wanted.add("year")
    for group in groups:
        allowed.add(float(len(group["rows"])))
        for row in group["rows"]:
            for field in wanted:
                value = row.get(field)
                if isinstance(value, (int, float)) and not isinstance(
                    value, bool
                ):
                    allowed.add(float(value))
    return allowed


def _result(reply, source, reason=None, calls=0, car_ids=None):
    """Builds the result dictionary shared by the public functions."""
    return {
        "reply": reply,
        "source": source,
        "reason": reason,
        "llm_calls": calls,
        "car_ids": car_ids or [],
    }


# --------------------------------------------------------------------------
# Questions about the shown cars as a group: computed in Python
# --------------------------------------------------------------------------

_GROUP_INTENT = re.compile(
    grounding.light_normalize(
        r"which (?:one|car|is|of)|أنهي|انهي|أيهم|ايهم|ايه اللي"
    )
)
# (field, "min"/"max", English label, Arabic label, pattern)
_SUPERLATIVES = [
    (f, d, en, ar, re.compile(grounding.light_normalize(p)))
    for f, d, en, ar, p in [
        (
            "price_egp",
            "min",
            "cheapest",
            "الأرخص",
            r"cheap|lowest price|least expensive|ارخص|أرخص|اقل سعر|أقل سعر",
        ),
        (
            "price_egp",
            "max",
            "most expensive",
            "الأغلى",
            r"most expensive|highest price|اغلى|أغلى",
        ),
        (
            "trunk_capacity_l",
            "max",
            "one with the biggest trunk",
            "صاحبة أكبر شنطة",
            r"(?:biggest|largest) (?:trunk|boot)|most (?:trunk|boot|luggage) space|أكبر شنطة|اكبر شنطة|أوسع شنطة",
        ),
        (
            "year",
            "max",
            "newest",
            "الأحدث",
            r"newest|latest|most recent|أحدث|احدث|أجدد",
        ),
        (
            "horsepower",
            "max",
            "most powerful",
            "الأقوى",
            r"most powerful|highest horsepower|fastest|أقوى|اقوى|أسرع",
        ),
        (
            "fuel_consumption",
            "min",
            "most economical",
            "الأوفر في البنزين",
            r"most economical|lowest (?:fuel )?consumption|most fuel efficient|اقتصادية|أقل استهلاك|اقل استهلاك",
        ),
        (
            "airbags",
            "max",
            "one with the most airbags",
            "صاحبة أكتر وسايد هوائية",
            r"safest|most airbags|أكتر وسايد|اكتر وسايد|أكتر وسائد",
        ),
        (
            "mileage_km",
            "min",
            "one with the lowest mileage",
            "الأقل في الممشى",
            r"lowest mileage|least mileage|أقل ممشى|اقل ممشى",
        ),
        (
            "seats",
            "max",
            "one with the most seats",
            "صاحبة أكتر مقاعد",
            r"most seats|أكتر مقاعد|اكتر مقاعد",
        ),
    ]
]


def _group_question(message):
    """Finds a 'which one is the cheapest?' style question."""
    text = grounding.light_normalize(message)
    if not _GROUP_INTENT.search(text):
        return None
    for spec in _SUPERLATIVES:
        if spec[4].search(text):
            return spec
    return None


def _group_answer(spec, last_results, language):
    """Answers a group question in Python from the shown cars."""
    field, direction, label_en, label_ar, _ = spec
    ar = language == "ar"
    rows = retrieval.get_rows(last_results)
    candidates = [r for r in rows if r.get(field) is not None]
    if field == "fuel_consumption":
        candidates = [
            r for r in candidates if not r["is_ev"]
        ] or candidates  # kWh != liters
    if field == "mileage_km":
        candidates = [r for r in candidates if r["condition"] == "Used"]
    if not candidates:
        return _result(replies.not_in_data(language), "template", "not_in_data")
    best = (min if direction == "min" else max)(r[field] for r in candidates)
    winners = [
        (i + 1, r)
        for i, r in enumerate(rows)
        if r in candidates and r[field] == best
    ]
    names = [f"{r['brand']} {r['model']} {r['trim']}" for _, r in winners]
    unit = winners[0][1]["fuel_consumption_unit"]
    value = _fmt(field, best, ar, unit)
    where = (
        render.format_positions([p for p, _ in winners], ar)
        + " ("
        + ((" و" if ar else " and ").join(names))
        + ")"
    )
    if ar:
        text = f"من العربيات اللي وريتهالك، {label_ar} هي {where}: {value}."
    else:
        text = (
            f"Among the cars I showed you, the {label_en} is {where}: {value}."
        )
    return _result(
        text + "\n\n" + replies.next_step(language),
        "template",
        car_ids=[r["car_id"] for _, r in winners],
    )


# --------------------------------------------------------------------------
# Public functions
# --------------------------------------------------------------------------


def answer_question(message, state, language="en", llm=safe_call.safe_call_llm):
    """Answers a question about one car or about the shown cars.

    Args:
        message: The user's question.
        state: The conversation state. ``last_results`` (the car ids shown) is
            needed for "the second one" and "which one".
        language: ``"en"`` or ``"ar"``.
        llm: Function that sends a prompt to the LLM. Replaceable for tests.

    Returns:
        A dict with ``reply``, ``source`` (``"llm"``, ``"fallback"`` or
        ``"template"``), ``reason``, ``llm_calls`` and ``car_ids``.
    """
    ar = language == "ar"
    last = (state or {}).get("last_results") or []
    found = retrieval.resolve_cars(message, last)
    status = found["status"]

    if status == "not_found":
        spec = _group_question(message)
        if spec and last:
            return _group_answer(spec, last, language)
        status = "no_results" if spec else "not_found"
    if status == "brand_only":
        brand = found["brands"][0]
        models = sorted(
            dataset.CARS[dataset.CARS.brand == brand].model.unique()
        )
        return _result(
            replies.which_car(
                language, "brand_only", brand=brand, models=models
            ),
            "template",
            "brand_only",
        )
    if status in ("not_found", "no_results", "out_of_range"):
        return _result(
            replies.which_car(language, status, shown=len(last)),
            "template",
            status,
        )

    groups = found["groups"]
    ids = [r["car_id"] for g in groups for r in g["rows"]]
    offer = "\n\n" + replies.next_step(language)

    def fallback(reason):
        return _result(
            _python_answer(message, groups, ar) + offer,
            "fallback",
            reason,
            1,
            ids,
        )

    if _UNSUPPORTED.search(
        grounding.light_normalize(message)
    ):  # no LLM call needed
        return _result(
            replies.not_in_data(language), "template", "not_in_data", 0, ids
        )

    raw = llm(build_prompt(message, groups, language))
    if raw is None:
        return fallback("llm_unreachable")
    parsed = _parse(raw)
    if parsed is None:
        return fallback("bad_json")
    if not parsed["answerable"]:
        if detect_fields(message):  # we KNOW the data has that field
            return fallback("llm_refused")
        return _result(
            replies.not_in_data(language), "template", "not_in_data", 1, ids
        )

    reply = parsed["reply"]
    has_arabic = bool(re.search(r"[\u0600-\u06FF]", reply))
    if has_arabic != ar:
        return fallback("wrong_language")
    if len(reply) > MAX_ANSWER_CHARS:
        return fallback("too_long")
    models = {r["model"] for g in groups for r in g["rows"]}
    check = grounding.check_reply(
        reply,
        _allowed_numbers(groups, detect_fields(message)),
        models,
        [g["label"] for g in groups],
        language=language,
    )
    if not check["ok"]:
        return fallback("failed_check")
    return _result(reply + offer, "llm", None, 1, ids)


def compare_reply(message, state, language="en"):
    """Compares shown cars side by side, written by Python.

    Args:
        message: The user's message ("compare the first and the third").
        state: The conversation state with ``last_results`` and
            ``requirements``.
        language: ``"en"`` or ``"ar"``.

    Returns:
        The same dict as ``answer_question``.
    """
    last = (state or {}).get("last_results") or []
    if len(last) < 2:
        return _result(
            replies.need_two_cars(language), "template", "need_two_cars"
        )

    wanted = [
        i
        for i in retrieval.find_ordinals(retrieval.normalize_tokens(message))
        if i < len(last)
    ]
    positions = [i + 1 for i in wanted] if len(wanted) >= 2 else [1, 2]
    ids = [last[p - 1] for p in positions]

    frame = dataset.CARS.set_index("car_id", drop=False).loc[ids].copy()
    requirements = (state or {}).get("requirements") or {}
    frame["over_budget_pct"] = 0.0
    if requirements.get("max_price"):
        over = (
            (frame.price_egp - requirements["max_price"])
            / requirements["max_price"]
        ).clip(lower=0)
        pct = (over * 100).round(1)
        frame["over_budget_pct"] = pct.where(
            pct <= recommender.BUDGET_FLEX * 100, 0.0
        )  # the recommender never shows more

    facts = facts_lib.build_facts(requirements, frame)
    for car, position in zip(facts["cars"], positions):
        car["position"] = position  # keep the numbers the user knows
    reply = render.render_reply(
        facts,
        {},
        language,
        intro=replies.compare_intro(language),
        closing=replies.next_step(language),
    )
    return _result(reply, "template", None, 0, ids)
