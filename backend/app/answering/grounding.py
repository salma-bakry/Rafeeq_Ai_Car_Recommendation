"""Groundedness: make sure a reply only says what the dataset says.

Main functions:
    check_reply / check_against_facts: is every number in the reply one of
        the allowed numbers?
    fallback_reply: a plain-Python reply built only from the facts.
    detect_language, find_numbers: small helpers.

How the check works (no LLM, instant):

1. Take the reply text, remove the names of the shown cars (so "Ioniq 5" or
   "sDrive18i" do not count as numbers) and unit labels (so the 100 in
   "L/100km" does not count).
2. Find every number: digits ("1,500,000", "9.1", Arabic digits),
   "1.5 million" / "900k" / "900 ألف" / "1.5 مليون", and spelled-out numbers
   right before a spec word ("seven seats").
3. Every number must be in the allowed set (taken from the facts).
4. A car name that is not among the shown cars is rejected.
5. Claims the dataset cannot support (reliability, maintenance, warranty...)
   are rejected.
6. Internal names such as ``lowest_price`` are rejected, and (for Arabic) so
   are English words.
7. ``check_car_text`` checks the short text of ONE car against that car's
   own numbers, so a real number attached to the wrong car is caught there.
   (``check_against_facts``, used on a whole reply, only knows "is this
   number somewhere in the facts".)

Limits, said plainly:
    * check_against_facts cannot tell which car a number belongs to;
      check_car_text can.
    * "1.5 million" style numbers may be up to 1% off (a rounded price).
      Plain digits must match exactly.
    * Spelled-out numbers are only caught next to a spec word. "one" and
      "two" alone are ignored.
    * The claim check is a keyword list, not understanding. It also rejects
      "I have no data about maintenance", so use ``check_claims=False`` for
      replies that only say what is missing.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

import math
import re

from app.answering import facts as facts_lib
from app.answering import render
from app.catalog import retrieval

# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------


def light_normalize(text):
    """Normalizes text so patterns can be compared reliably.

    Lowercases, uses the same Arabic letter forms as ``retrieval`` and converts
    Arabic digits and separators to ASCII.

    Args:
        text: Any text.

    Returns:
        The normalized text.
    """
    t = (
        retrieval.AR_MARKS.sub("", text.lower())
        .translate(retrieval.AR_MAP)
        .translate(retrieval.AR_DIGITS)
    )
    return t.replace("٬", ",").replace("٫", ".")


def detect_language(text):
    """Detects the language of a message.

    Args:
        text: Any text.

    Returns:
        ``"ar"`` if the text has Arabic letters, otherwise ``"en"``.
    """
    return "ar" if re.search(r"[\u0600-\u06FF]", text) else "en"


# --------------------------------------------------------------------------
# Finding numbers
# --------------------------------------------------------------------------

# "9.1 L/100km", "9.1 liters per 100 km", "5.4 لتر في كل 100 كيلومتر", "17
# كيلوواط ساعة لكل 100 كم" ...
_UNIT_RE = re.compile(
    "|".join(
        [
            r"(?<![a-z])(?:k?wh|l|litres?|liters?)\s*(?:/|per|every|each)?\s*100\s*(?:km|kms|kilomet(?:er|re)s?)(?![a-z])",
            light_normalize(
                r"(?:لتر|لترات|كيلوواط\s*ساعة)\s*(?:/|لكل|في كل|في|كل|ل)?\s*100\s*(?:كم|كيلومتر|كيلو)"
            ),
        ]
    )
)

_MULT = {
    "million": 1e6,
    "thousand": 1e3,
    "k": 1e3,
    "m": 1e6,
    "مليون": 1e6,
    "الف": 1e3,
}
# thousands may be separated by a comma, a space, or a non-breaking space:
# 1,500,000 / 1 500 000
_NUM_RE = re.compile(
    r"(?<![\w.,])(?P<num>\d{1,3}(?:[, \u00a0\u202f]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s*(?P<mult>million|thousand|k|m|مليون|الف)(?!\w))?"
)

_EN_WORDS = {
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "hundred": 100,
    "thousand": 1000,
    "million": 1_000_000,
}
_EN_NOUNS = (
    r"seats?|seater|seaters|airbags?|liters?|litres?|horsepower|hp|km|kilometers?|"
    r"kilometres?|years?|doors?|egp|pounds?|percent|cc"
)
_EN_WORD_RE = re.compile(
    rf"\b(?P<w>{'|'.join(_EN_WORDS)})(?:-\w+)?\s+(?P<noun>{_EN_NOUNS})\b"
)

_AR_WORDS = {
    light_normalize(k): v
    for k, v in {
        "اتنين": 2,
        "اثنين": 2,
        "تلاتة": 3,
        "ثلاثة": 3,
        "اربعة": 4,
        "أربعة": 4,
        "خمسة": 5,
        "ستة": 6,
        "سبعة": 7,
        "تمانية": 8,
        "ثمانية": 8,
        "تسعة": 9,
        "عشرة": 10,
        "مليون": 1_000_000,
    }.items()
}
_AR_NOUNS = "|".join(
    light_normalize(n)
    for n in [
        "مقاعد",
        "مقعد",
        "وسايد",
        "وسادة",
        "لتر",
        "حصان",
        "كم",
        "جنيه",
        "سنة",
        "سنين",
        "ابواب",
        "باب",
        "بالمية",
        "في المية",
    ]
)
_AR_WORD_RE = re.compile(
    rf"(?<!\w)(?P<w>{'|'.join(_AR_WORDS)})\s+(?P<noun>{_AR_NOUNS})(?!\w)"
)


def find_numbers(text):
    """Finds every number in a text.

    Args:
        text: The text to scan.

    Returns:
        A list in reading order, for example
        ``[{"text": "1,500,000", "value": 1500000.0, "approx": False}]``.
        ``approx`` is True for "1.5 million" / "900k" style numbers.
    """
    t = _UNIT_RE.sub(" ", light_normalize(text))
    found = []

    def grab(m):
        value = float(re.sub(r"[, \u00a0\u202f]", "", m.group("num")))
        mult = m.group("mult")
        if mult:
            value *= _MULT[mult]
        found.append(
            {"text": m.group(0).strip(), "value": value, "approx": bool(mult)}
        )
        return " "

    rest = _NUM_RE.sub(
        grab, t
    )  # digits first; their "million" must not count twice
    for regex, table in ((_EN_WORD_RE, _EN_WORDS), (_AR_WORD_RE, _AR_WORDS)):
        for m in regex.finditer(rest):
            found.append(
                {
                    "text": m.group(0).strip(),
                    "value": float(table[m.group("w")]),
                    "approx": False,
                }
            )
    return found


def _is_allowed(value, approx, allowed):
    """Checks a number against the allowed set (1% slack if approx)."""
    if any(math.isclose(value, a, abs_tol=1e-6) for a in allowed):
        return True
    if approx:  # "1.5 million" for 1,505,000
        return any(a and abs(value - a) / a <= 0.01 for a in allowed)
    return False


# --------------------------------------------------------------------------
# Removing car names, finding unknown cars, unsupported claims
# --------------------------------------------------------------------------

# model names that are also ordinary English words: never flag them as
# "unknown cars"
_COMMON_WORD_MODELS = {
    "Superb",
    "Swift",
    "Venue",
    "Seal",
    "Dashing",
    "Territory",
    "Dolphin",
    "Groove",
    "Sunny",
    "Kicks",
    "Duster",
}

_CLAIM_PATTERNS = [
    re.compile(p)
    for p in [
        r"\breliab",
        r"\bresale\b",
        r"\bmaintenance\b",
        r"\bspare parts?\b",
        r"\bwarrant",
        r"\bdurab",
        r"\bdepreciat",
        r"\bcrash[- ]test",
        r"\bsafety rating",
        r"\btop speed\b",
        r"\bacceleration\b",
        light_normalize("قطع غيار"),
        light_normalize("صيانة|صيانت"),
        light_normalize("ضمان"),
        light_normalize("اعادة بيع|ريسيل"),
        light_normalize("موثوق"),
        light_normalize("تسارع"),
        light_normalize("متانة"),
        # "no flaws / no trade-offs / perfect": the data has nothing
        # on flaws, so "none" is invented too
        r"\bno (?:\w+ ){0,2}(?:trade-?offs?|downsides?|drawbacks?|flaws?|disadvantages?|weaknesses?)\b",
        r"\bflawless\b",
        r"\bperfect\b",
        r"\bnothing to worry\b",
        light_normalize(
            r"(?:مفيش|بدون|من غير|لا يوجد|خالية من|ما فيهاش)\s*(?:فيها\s*)?(?:أي\s*)?(?:ال)?عيوب"
        ),
        light_normalize(r"مش هتحس\s*(?:ب)?(?:أي)?\s*عيوب"),
    ]
]


def _name_patterns(models, names):
    """Builds regular expressions that match the shown car names."""
    token_lists = set()
    for name in names:
        tokens = tuple(re.findall(r"\w+", light_normalize(name)))
        if tokens:
            token_lists.add(tokens)
    for alias, model in retrieval.MODEL_ALIASES.items():
        if model in models:
            token_lists.add(alias)
    ordered = sorted(token_lists, key=lambda t: (-len(t), -len("".join(t))))
    return [
        re.compile(
            r"(?<!\w)(?:[وبفكل]?ال)?"
            + r"[\s\-]*".join(map(re.escape, t))
            + r"(?!\w)"
        )
        for t in ordered
    ]


_KEY_RE = re.compile(r"\b[a-z]+(?:_[a-z]+)+\b")  # lowest_price, price_egp ...
_LATIN_WORD_RE = re.compile(r"[a-z]{3,}")
_LATIN_OK_IN_ARABIC = {
    "egp",
    "suv",
    "mpv",
    "kwh",
    "cng",
}  # units / body types (2-letter ones are ignored anyway)


def check_reply(
    reply,
    allowed_numbers,
    shown_models,
    shown_names=(),
    check_claims=True,
    language=None,
):
    """Checks an LLM or template text against the allowed facts.

    Args:
        reply: The text to check.
        allowed_numbers: Set of floats the reply may use.
        shown_models: Model names that may be mentioned, for example
            ``{"Tucson", "Ioniq 5"}``.
        shown_names: Full names, for example ``["BMW X1 sDrive18i"]``. Their
            digits are ignored.
        check_claims: False to skip the unsupported-claims keyword check.
        language: ``"ar"`` also rejects English words (car names and units are
            fine).

    Returns:
        A dict with ``ok`` (True when nothing is wrong) and the lists
        ``bad_numbers``, ``unknown_cars``, ``unsupported_claims``,
        ``leaked_keys`` and ``foreign_words``.
    """
    text = _UNIT_RE.sub(" ", light_normalize(reply))
    for pattern in _name_patterns(set(shown_models), shown_names):
        text = pattern.sub(" ", text)

    bad_numbers = [
        n["text"]
        for n in find_numbers(text)
        if not _is_allowed(n["value"], n["approx"], allowed_numbers)
    ]

    mentioned, _, _ = retrieval.find_models_and_brands(
        retrieval.normalize_tokens(reply)
    )
    unknown_cars = [
        m
        for m in dict.fromkeys(mentioned)
        if m not in shown_models and m not in _COMMON_WORD_MODELS
    ]

    claims = []
    if check_claims:
        light = light_normalize(reply)
        claims = [p.pattern for p in _CLAIM_PATTERNS if p.search(light)]

    leaked_keys = sorted(set(_KEY_RE.findall(light_normalize(reply))))

    foreign_words = []
    if language == "ar":
        words = _LATIN_WORD_RE.findall(
            text
        )  # text: names and unit labels already removed
        foreign_words = sorted(
            {w for w in words if w not in _LATIN_OK_IN_ARABIC}
            - set(leaked_keys)
        )

    return {
        "ok": not (
            bad_numbers
            or unknown_cars
            or claims
            or leaked_keys
            or foreign_words
        ),
        "bad_numbers": bad_numbers,
        "unknown_cars": unknown_cars,
        "unsupported_claims": claims,
        "leaked_keys": leaked_keys,
        "foreign_words": foreign_words,
    }


def check_car_text(text, car, facts, language="en"):
    """Checks the short "why" text of ONE car.

    Numbers must belong to THAT car, or be the user's own numbers, or be the
    budget flexibility when this very car is over budget. Mentioning any other
    car is rejected, so the text cannot compare cars: comparisons are written
    by ``render.py``.

    Args:
        text: The text to check.
        car: The car's dict from the facts.
        facts: The whole facts dictionary.
        language: ``"en"`` or ``"ar"``.

    Returns:
        The same dict as ``check_reply``.
    """
    allowed = facts_lib.facts_numbers(car) | facts_lib.facts_numbers(
        {"requirements": facts.get("requirements", {})}
    )
    note = facts.get("budget_note")
    if note and "over_budget_pct" in car:
        allowed.add(float(note["flex_percent"]))
    model = retrieval.get_rows([car["car_id"]])[0]["model"]
    return check_reply(text, allowed, {model}, [car["name"]], language=language)


def check_against_facts(reply, facts, check_claims=True):
    """Runs ``check_reply`` with everything taken from a facts dictionary.

    Args:
        reply: The text to check.
        facts: A facts dictionary from ``facts.build_facts``.
        check_claims: False to skip the unsupported-claims keyword check.

    Returns:
        The same dict as ``check_reply``.
    """
    cars = facts.get("cars", [])
    allowed = facts_lib.facts_numbers(facts) | {
        float(i) for i in range(1, len(cars) + 1)
    }
    models = {
        row["model"] for row in retrieval.get_rows([c["car_id"] for c in cars])
    }
    return check_reply(
        reply, allowed, models, [c["name"] for c in cars], check_claims
    )


# --------------------------------------------------------------------------
# Fallback reply: plain Python, built only from the facts
# --------------------------------------------------------------------------


def fallback_reply(facts, language="en"):
    """Builds the complete reply without any LLM text.

    Every number comes straight from the facts, so it always passes
    ``check_against_facts``. The +10% is mentioned only for cars that are over
    budget.

    Args:
        facts: A facts dictionary from ``facts.build_facts``.
        language: ``"en"`` or ``"ar"``.

    Returns:
        The reply text (see ``render.py``).
    """
    return render.render_reply(facts, {}, language)
