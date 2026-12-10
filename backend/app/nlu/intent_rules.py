"""Keyword rules: what should the chatbot do with this message?

No LLM calls here. Everything is plain Python, so routing is free and
instant.

Main idea: once a search exists, any message that is not a question, a
comparison, or small talk goes to ``followup.update_requirements``. That
function already knows how to tweak the old requirements OR start fresh, so
we do not need to guess which one the user meant.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

import functools
import re

from app.catalog import dataset

# --------------------------------------------------------------------------
# Pattern lists
# --------------------------------------------------------------------------

COMPARE_PATTERNS = [
    r"\bcompare\b",
    r"\bcomparison\b",
    r"\bfirst two\b",
    r"\bside by side\b",
    r"\bdifference between\b",
    r"\bversus\b",
    r"\bvs\b",
    r"قارن",
    r"مقارنة",
    r"أول عربيتين",
    r"اول عربيتين",
    r"الاتنين",
    r"جنب بعض",
    r"الفرق بين",
]

SMALLTALK_PATTERNS = [
    r"^(hi|hello|hey)[, ]+how are you\??[!. ]*$",
    r"^(hi|hello|hey|good morning|good evening)[!. ]*$",
    r"^(thanks|thank you|bye|goodbye)[!. ]*$",
    r"^(مرحبا|أهلا|اهلا|السلام عليكم|هاي|شكرا|شكراً)[!. ]*$",
]

# "the first one", "the second", "this car", "التانية" ...
ORDINAL_PATTERNS = [
    r"\b(first|second|third|1st|2nd|3rd) one\b",
    r"\bthe (first|second|third)\b",
    r"\b(this|that) (one|car)\b",
    r"\b(option|number|result) [123]\b",
    r"\bwhich one\b",
    r"الأولى|الاولى|التانية|الثانية|التالتة|الثالثة",
    r"العربية دي|العربية دى|السيارة دي",
]

# words that say WHICH FACT the user wants about a car
SPEC_PATTERNS = [
    r"\bprice\b",
    r"\bcost\b",
    r"\bhow much\b",
    r"\btrunk\b",
    r"\bboot\b",
    r"\bfuel\b",
    r"\bconsumption\b",
    r"\bhorsepower\b",
    r"\bhp\b",
    r"\bseats\b",
    r"\bairbags?\b",
    r"\bmileage\b",
    r"\btransmission\b",
    r"\bengine\b",
    r"\byear\b",
    r"سعر",
    r"سعة",
    r"شنطة",
    r"استهلاك",
    r"حصان",
    r"مقاعد",
    r"وسايد",
]

# a question word at the START (English) or anywhere as a whole word (Arabic)
QUESTION_START = r"^(what|what's|whats|how|is|are|does|which|tell me)\b"
QUESTION_WORD_AR = r"(?<!\w)(كام|ايه|إيه|ليه)(?!\w)"

RANKING_QUESTION_PATTERNS = [
    r"\b(cheapest|most expensive)\b",
    r"\b(lowest|highest)\s+(price|mileage|fuel consumption|horsepower)\b",
    r"\b(most|least)\s+(expensive|cheap|powerful|economical)\b",
]

# words that show the user wants RECOMMENDATIONS, not a fact about one car
WANTS_RECOMMENDATIONS = [
    r"\brecommend",
    r"\bsuggest",
    r"\bbest\b",
    r"\bgood\b",
    r"\bcheap",
    r"\bunder\b",
    r"\bbelow\b",
    r"\bless than\b",
    r"\baround\b",
    r"\bbudget\b",
    r"\bup to\b",
    r"\bcars\b",
    r"\bany\b",
    r"\bthere\b",
    r"احسن",
    r"أحسن",
    r"رشح",
    r"انصح",
    r"أنصح",
    r"ميزانية",
    r"تحت",
    r"بحدود",
    r"حوالي",
    r"عائلية",
]

REFINE_PATTERNS = [
    r"\bcheaper\b",
    r"\bmore expensive\b",
    r"\bhigher budget\b",
    r"\bmore options\b",
    r"\bmore spacious\b",
    r"\bsafer\b",
    r"\bfaster\b",
    r"\bforget\b",
    r"\bremove\b",
    r"\bwithout\b",
    r"\blower\b",
    r"\bmake it\b",
    r"أرخص",
    r"اغلى",
    r"أغلى",
    r"أوسع",
    r"مساحة أكبر",
    r"أمان أكتر",
    r"أسرع",
    r"انسى",
    r"شيل",
    r"من غير",
    r"خليها",
]

SEARCH_PATTERNS = [
    r"\bneed\b",
    r"\bwant\b",
    r"\blooking for\b",
    r"\bbuy\b",
    r"\bcars?\b",
    r"\bvehicles?\b",
    r"\bsuvs?\b",
    r"\bsedans?\b",
    r"\bhatchbacks?\b",
    r"عايز",
    r"عايزة",
    r"محتاج",
    r"محتاجة",
    r"بدور على",
    r"شراء",
    r"عربية",
    r"سيارة",
]

# "Thanks, that's helpful!" - only used when nothing else matched
LOOSE_SMALLTALK = (
    r"^(thanks|thank you|thx|great|perfect|awesome|شكرا|شكراً|تسلم)"
)

# numbers and money words ("200k budget", "1.5 million, 5 seats")
NUMBER_OR_MONEY = r"\d|مليون|ألف|الف|جنيه|\bmillion\b|\bthousand\b"

# words that show a message carries a car preference (used to skip the LLM
# fallback)
PREFERENCE_WORDS = [
    r"\b(suv|sedan|hatchback|crossover|mpv|pickup|jeep)s?\b",
    r"\b(diesel|petrol|gasoline|hybrid|electric|ev)\b",
    r"\b(automatic|manual|new|used|seats?|seater|family|city|highway|cheap|safe|safety)\b",
    r"\b(economy|economical|efficient|spacious|space|trunk|fuel|luxury|bigger|larger|smaller|sporty|powerful)\b",
    r"بنزين|ديزل|كهرباء|كهربائية|اوتوماتيك|أوتوماتيك|مانيوال|جديدة|مستعملة|زيرو|مقاعد|عائلة|عائلية|مدينة|رخيصة|اقتصادية",
]

ARABIC_BRANDS = [
    "تويوتا",
    "هيونداي",
    "كيا",
    "نيسان",
    "شيفروليه",
    "ميتسوبيشي",
    "سوزوكي",
    "مرسيدس",
    "بي ام",
    "اودي",
    "أودي",
    "فولكس",
    "فورد",
    "بيجو",
    "رينو",
    "سكودا",
    "فيات",
    "شيري",
    "جيلي",
    "هافال",
    "ام جي",
    "بي واي دي",
]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _matches_any(patterns, text):
    """Returns True if any regular expression matches the text."""
    return any(re.search(p, text) for p in patterns)


@functools.lru_cache(maxsize=1)
def _known_brands():
    """Returns the brand names from the dataset, in lowercase."""
    return frozenset(str(b).lower() for b in dataset.CARS["brand"].unique())


@functools.lru_cache(maxsize=1)
def _known_models():
    """Returns dataset model names (lowercase, with letters, 3+ chars)."""
    models = {str(m).lower() for m in dataset.CARS["model"].unique()}
    return frozenset(
        m for m in models if len(m) >= 3 and re.search(r"[a-z]", m)
    )


def _mentions_model(text):
    """Returns True if the text names a model from the dataset."""
    return any(
        re.search(rf"(?<!\w){re.escape(m)}(?!\w)", text)
        for m in _known_models()
    )


def _mentions_brand(text):
    """Returns True if the text names a brand (English or Arabic)."""
    if any(
        re.search(rf"(?<!\w){re.escape(b)}(?!\w)", text)
        for b in _known_brands()
    ):
        return True
    return any(b in text for b in ARABIC_BRANDS)


def _is_question(text):
    """Checks whether the text is a question about ONE car.

    A question about a shown result or a named model is not a request for new
    recommendations.

    Args:
        text: The lowercase message.

    Returns:
        True for questions such as "Is the Tucson automatic?".
    """

    if _matches_any(ORDINAL_PATTERNS, text):
        return True

    # Questions asking about the cheapest or most expensive car
    if re.search(r"\b(cheapest|most expensive)\b", text):
        return True

    asks = re.search(QUESTION_START, text) or re.search(QUESTION_WORD_AR, text)

    if asks and _mentions_model(text):
        return True  # "Is the Tucson automatic?"

    return bool(
        asks
        and _matches_any(SPEC_PATTERNS, text)
        and not _matches_any(WANTS_RECOMMENDATIONS, text)
    )


# --------------------------------------------------------------------------
# Public functions
# --------------------------------------------------------------------------


def classify_message(message: str) -> str:
    """Classifies a message by the first keyword rule that matches.

    Args:
        message: What the user typed.

    Returns:
        One of ``compare``, ``smalltalk``, ``question``, ``refine``,
        ``search`` or ``unclear``.
    """
    text = message.lower().strip()

    if _matches_any(COMPARE_PATTERNS, text):
        return "compare"
    if _matches_any(SMALLTALK_PATTERNS, text):
        return "smalltalk"
    if _is_question(text):
        return "question"
    if _matches_any(REFINE_PATTERNS, text):
        return "refine"
    if _matches_any(SEARCH_PATTERNS, text):
        return "search"
    if re.search(LOOSE_SMALLTALK, text) and len(text.split()) <= 6:
        return "smalltalk"
    return "unclear"


def has_active_search(state: dict) -> bool:
    """Checks whether the conversation already holds at least one requirement.

    Args:
        state: The conversation state (``{"requirements": {...}, ...}``).

    Returns:
        True if some requirement has a value.
    """
    requirements = (state or {}).get("requirements") or {}
    return any(
        v is not None and v != [] and v != "" for v in requirements.values()
    )


def matched_intents(text: str) -> set:
    """Finds every rule category that matches, not only the first.

    Args:
        text: The lowercase message.

    Returns:
        A set of ``compare``, ``question``, ``refine`` and ``search``.
    """
    found = set()
    if _matches_any(COMPARE_PATTERNS, text):
        found.add("compare")
    if _is_question(text):
        found.add("question")
    if _matches_any(REFINE_PATTERNS, text):
        found.add("refine")
    if _matches_any(SEARCH_PATTERNS, text):
        found.add("search")
    return found


def is_uncertain(message: str, state: dict = None) -> bool:
    """Decides whether the rules should NOT decide alone.

    The LLM fallback is used when either:

    * nothing matched and the message carries no preference word, number,
      brand or model name, or
    * the message matched a question rule AND a search/refine rule.

    Args:
        message: What the user typed.
        state: The conversation state (not used yet, kept for symmetry with
            ``decide_action``).

    Returns:
        True if one LLM call should decide instead of the rules.
    """
    text = message.lower().strip()
    if _matches_any(SMALLTALK_PATTERNS, text):
        return False

    found = matched_intents(text)
    if not found:
        if re.search(LOOSE_SMALLTALK, text) and len(text.split()) <= 6:
            return False
        looks_like_preference = (
            re.search(NUMBER_OR_MONEY, text)
            or _mentions_brand(text)
            or _mentions_model(text)
            or _matches_any(PREFERENCE_WORDS, text)
        )
        return not looks_like_preference

    if "compare" in found:
        return False  # compare keywords are explicit, so compare wins
    if "question" in found and found & {"refine", "search"}:
        return True  # e.g. "Is the first one a good car?" - ask the LLM
    return False


def decide_action(message: str, state: dict) -> str:
    """Chooses what the chatbot does with a message.

    Args:
        message: What the user typed.
        state: The conversation state.

    Returns:
        One of ``search``, ``refine``, ``question``, ``compare``, ``smalltalk``
        or ``clarify``.
    """
    intent = classify_message(message)

    if intent == "smalltalk":
        return "smalltalk"

    if intent == "compare":
        last_results = state.get("last_results") or []
        return "compare" if len(last_results) >= 2 else "clarify"

    if intent == "question":
        return "question"

    # search / refine / unclear
    if has_active_search(state):
        # a search already exists: update_requirements decides tweak
        # vs fresh start
        return "refine"

    if intent == "refine":
        return "clarify"  # "make it cheaper" but nothing to change yet

    if intent == "search":
        return "search"

    # unclear + no search yet: go to the extractor only if the message
    # looks like
    # it carries a preference (a number, money word, or a brand). Else ask.
    text = message.lower()
    if re.search(NUMBER_OR_MONEY, text) or _mentions_brand(text):
        return "search"
    return "clarify"


def has_usable_requirements(requirements: dict) -> bool:
    """Checks whether the user gave at least one useful preference.

    Args:
        requirements: A requirements dictionary.

    Returns:
        True if any field (or the usage list) has a value.
    """
    if not requirements:
        return False

    for key, value in requirements.items():
        if key == "usage":
            if isinstance(value, list) and len(value) > 0:
                return True
        elif value is not None and value != "":
            return True

    return False


def get_search_status(results) -> str:
    """Tells whether the recommendation results are sufficient.

    Args:
        results: The DataFrame returned by ``recommender.recommend``.

    Returns:
        ``no_match``, ``few_results`` (fewer than 3) or ``enough_results``.
    """
    if results is None or len(results) == 0:
        return "no_match"

    if len(results) < 3:
        return "few_results"

    return "enough_results"
