"""Explanations: the LLM adds a short "why" text under each recommended car.

The pipeline::

    results (DataFrame from recommend())
        -> build_facts()        the only information the LLM sees
        -> ONE LLM call         {"cars": [{"position": 1, "why": "..."}, ...]}
        -> check EACH text      language, length, that car's own numbers,
                                no other car, no internal names, no
                                unsupported claims, no duplicates
        -> render_reply()       Python writes intro, specs, over-budget
                                line, "At a glance" and the closing question
                                around the good texts

A bad text is dropped alone; the rest of the reply is unaffected. With no
good text at all the reply is the plain Python one (still complete and
correct). LLM calls: 1 per reply, 0 if no car.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

import json
import re

from app.answering import facts as facts_lib
from app.answering import grounding
from app.answering import render
from app.llm import safe_call
from app.recommendation import recommender

MAX_WHY_CHARS = 600

_STRENGTH = {
    "lowest_price": "the cheapest of these cars",
    "largest_trunk": "the largest trunk of these cars",
    "most_airbags": "the most airbags of these cars",
    "most_powerful": "the highest horsepower of these cars",
    "newest": "the newest of these cars",
    "most_seats": "the most seats of these cars",
    "lowest_fuel_consumption": "the lowest fuel consumption of these (non-electric) cars",
    "lowest_mileage": "the lowest mileage of these used cars",
}
_TRADE_OFF = {
    "highest_price": "the most expensive of these cars",
    "smallest_trunk": "the smallest trunk of these cars",
    "fewest_airbags": "the fewest airbags of these cars",
    "least_powerful": "the lowest horsepower of these cars",
    "oldest": "the oldest of these cars",
    "fewest_seats": "the fewest seats of these cars",
    "highest_fuel_consumption": "the highest fuel consumption of these (non-electric) cars",
    "highest_mileage": "the highest mileage of these used cars",
}
_PRIORITY_WORDS = {
    "seats": "seats",
    "trunk": "trunk space",
    "airbags": "airbags (safety)",
    "fuel_economy": "low fuel consumption",
    "price": "low price",
    "horsepower": "power",
    "year": "how new the car is",
}


def _priorities(requirements):
    """Describes what matters to this user, in plain words.

    Only things the user actually said count: their usage, a budget, a seat
    count. (The recommender's DEFAULT usage is NOT a wish of the user.)
    """
    words = []
    usages = requirements.get("usage") or []
    if usages:
        weights = recommender.combine_weights(usages)
        words = [
            _PRIORITY_WORDS[c]
            for c, _ in sorted(weights.items(), key=lambda kv: -kv[1])
            if c in _PRIORITY_WORDS
        ]
    if requirements.get("max_price"):
        words.append("staying within the budget")
    if requirements.get("min_seats") and "seats" not in words:
        words.append("seats")
    return words


def _facts_for_prompt(facts):
    """Prepares the facts for the prompt.

    The LLM sees plain-word strengths and trade-offs instead of internal names,
    and a plain-words budget status instead of any budget number (Python writes
    the over-budget line).
    """
    has_budget = bool(facts["requirements"].get("max_price"))
    cars = []
    for car in facts["cars"]:
        c = {
            k: v
            for k, v in car.items()
            if k
            not in (
                "car_id",
                "highlights",
                "lowlights",
                "is_ev",
                "over_budget_pct",
            )
        }
        if has_budget:
            c["budget"] = (
                "a little over the user's budget (the exact figure is shown above your "
                "text: do not repeat any number or rule about it)"
                if "over_budget_pct" in car
                else "within the user's budget"
            )
        c["strengths"] = [_STRENGTH[h] for h in car.get("highlights", [])]
        c["trade_offs"] = [_TRADE_OFF[h] for h in car.get("lowlights", [])]
        cars.append(c)
    return {
        "cars_found": len(cars),
        "requirements": facts["requirements"],
        "what_matters_to_the_user": _priorities(facts["requirements"]),
        "cars": cars,
    }


def build_prompt(facts, language="en"):
    """Builds the explanation prompt.

    Args:
        facts: A facts dictionary from ``facts.build_facts``.
        language: ``"en"`` or ``"ar"``.

    Returns:
        The prompt text.
    """
    payload = _facts_for_prompt(facts)

    if language == "ar":
        language_rule = (
            "Arabic: simple, friendly Egyptian-style Arabic. Use no English words at all: "
            "write fuel types, gearboxes and car types in Arabic. Only the car name may "
            'stay in Latin letters, written exactly as in "name". Normal digits 0-9.'
        )
    else:
        language_rule = "English."

    return f"""
You are the explanation writer of a friendly car recommendation chatbot for the Egyptian market.
For each car below, write a short text that helps the user tell the cars apart.
Return ONLY a JSON object: {{"cars": [{{"position": 1, "why": "<text>"}}, ...]}} with one entry per car.

LANGUAGE: {language_rule}

TONE: warm and natural, like a friendly person who knows cars and is helping a friend choose.
Talk to the user ("you"). Short, easy sentences. No hype, no sales slogans.

FACTS (the only information you may use):
{json.dumps(payload, ensure_ascii=False)}

WHAT TO WRITE in each "why": 2 to 3 sentences.
 - Sentence 1: the main reason this car suits THIS user, tied to what_matters_to_the_user and
   requirements, with one specific fact of this car. If what_matters_to_the_user is empty, do not
   say what the user wants beyond their requirements.
 - Sentence 2: what sets this car apart from the others, from its "strengths". If it has none,
   say what makes it a sensible middle choice.
 - Sentence 3, ONLY if the car has "trade_offs" (or is a little over budget): its trade-off, honestly.
   If there is nothing to say, write only 2 sentences.
 The price, year, condition, seats, trunk, airbags and fuel consumption are already shown above
 your text, so do NOT list them again. Mention a number only when it is the reason.
 Do not copy the phrases of "strengths" and "trade_offs" word for word: say them naturally, for
 example "the biggest boot in this group". Vary the wording: write different texts for different
 cars, do not start two texts the same way, and do not use the same linking words in every text.

RULES
1. Use ONLY the FACTS. No outside knowledge about cars, brands or models. Say nothing about
   reliability, maintenance, resale value, spare parts, warranty, safety ratings, top speed or
   acceleration: the facts do not contain them.
2. Never say that a car has no flaws, no downsides or no trade-offs, and never call it perfect or
   flawless: the facts do not say that. If it has no trade-offs, just skip sentence 3.
3. Copy numbers exactly as in the facts (no rounding, no "about") and use only the numbers of
   the car you are writing about.
4. Never mention another car, and never compare with another car by name or number, and never
   write things like "the other model" or "the other Executive version": "strengths" and
   "trade_offs" already say how this car compares. Do not call it the best, cheapest... unless a
   strength says so.
5. Budget: each car has a "budget" field (only when the user gave a budget). Never write a number
   about the budget and never mention any budget flexibility or limit. Say a car is within the
   budget only if its "budget" field says so; if it is a little over, say so in words as its trade-off.
6. Never write field names, underscores, or the words "strengths" and "trade_offs".
7. Electric cars use kWh, not liters. Used cars: say it is used.
8. Plain text only: no lists, no bold, no tables.
"""


_TEXT_KEYS = ("why", "text", "explanation", "reason")
_SALVAGE = re.compile(
    r'"position"\s*:\s*"?(\d+)"?\s*,\s*"(?:why|text|explanation|reason)"\s*:\s*"((?:[^"\\]|\\.)*)"'
)


def _from_entries(entries):
    """Converts a list of ``{position, text}`` entries to a dict."""
    result = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        position = entry.get("position")
        if isinstance(position, str) and position.strip().isdigit():
            position = int(position)
        text = next(
            (entry[k] for k in _TEXT_KEYS if isinstance(entry.get(k), str)),
            None,
        )
        if (
            isinstance(position, int)
            and not isinstance(position, bool)
            and text is not None
        ):
            result[position] = text
    return result or None


def parse_explanations(raw):
    """Reads the LLM answer into ``{position: text}``.

    Accepts ``{"cars": [...]}`` or a bare list, positions as numbers or text,
    and salvages complete entries from broken or truncated JSON.

    Args:
        raw: The raw text returned by the LLM.

    Returns:
        The mapping, or None when nothing usable is there.
    """
    if not raw:
        return None
    text = re.sub(
        r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE
    ).strip()
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        data = _SALVAGE_SENTINEL
    if (
        data is not _SALVAGE_SENTINEL
    ):  # valid JSON: it must have the right shape
        entries = data.get("cars") if isinstance(data, dict) else data
        return _from_entries(entries) if isinstance(entries, list) else None
    salvaged = {}
    for m in _SALVAGE.finditer(raw):  # broken JSON: keep the complete entries
        try:
            salvaged[int(m.group(1))] = json.loads('"' + m.group(2) + '"')
        except json.JSONDecodeError:
            continue
    return salvaged or None


_SALVAGE_SENTINEL = object()


def _language_ok(text, language):
    """Checks that a text is in the requested language."""
    has_arabic = bool(re.search(r"[\u0600-\u06FF]", text))
    return has_arabic if language == "ar" else not has_arabic


def _vet(text, car, facts, language, seen):
    """Checks one "why" text.

    Returns:
        ``(reason, problems)`` when the text must be dropped, or
        ``(None, None)`` when it is fine.
    """
    if not isinstance(text, str) or not text.strip():
        return "empty", None
    text = text.strip()
    if len(text) > MAX_WHY_CHARS:
        return "too_long", None
    if not _language_ok(text, language):
        return "wrong_language", None
    check = grounding.check_car_text(text, car, facts, language)
    if not check["ok"]:
        return "failed_check", check
    key = re.sub(r"\W+", " ", text.lower()).strip()
    if key in seen:
        return "duplicate", None
    seen.add(key)
    return None, None


def explain_recommendations(
    requirements, results, language="en", llm=safe_call.safe_call_llm
):
    """Writes the full reply for a list of recommended cars.

    Args:
        requirements: The requirements the search used.
        results: The DataFrame returned by ``recommender.recommend``.
        language: ``"en"`` or ``"ar"``.
        llm: Function that sends a prompt to the LLM. Replaceable for tests.

    Returns:
        A dict with ``reply``, ``source``, ``reason``, ``dropped``, ``kept``
        (``{position: text}``) and ``llm_calls``. ``source`` is ``"llm"`` when
        every car got a text that passed the checks, ``"partial"`` when some
        texts were dropped, and ``"fallback"`` when no text was usable (the
        reason is then ``no_cars``, ``llm_unreachable``, ``bad_json`` or
        ``all_dropped``).
    """
    facts = facts_lib.build_facts(requirements, results)

    def result(
        reply,
        source,
        reason=None,
        dropped=None,
        calls=1,
        kept=None,
        raw_preview=None,
    ):
        out = {
            "reply": reply,
            "source": source,
            "reason": reason,
            "dropped": dropped or {},
            "kept": kept or {},
            "llm_calls": calls,
        }
        if raw_preview is not None:
            out["raw_preview"] = raw_preview
        return out

    if not facts["cars"]:
        return result(
            render.render_reply(facts, {}, language),
            "fallback",
            "no_cars",
            calls=0,
        )

    raw = llm(build_prompt(facts, language))
    if raw is None:
        return result(
            render.render_reply(facts, {}, language),
            "fallback",
            "llm_unreachable",
        )
    texts = parse_explanations(raw)
    if texts is None:
        return result(
            render.render_reply(facts, {}, language),
            "fallback",
            "bad_json",
            raw_preview=raw[:300],
        )

    kept, dropped, seen = {}, {}, set()
    for car in facts["cars"]:
        position = car["position"]
        if position not in texts:
            dropped[position] = {"reason": "missing", "problems": None}
            continue
        reason, problems = _vet(texts[position], car, facts, language, seen)
        if reason:
            dropped[position] = {"reason": reason, "problems": problems}
        else:
            kept[position] = texts[position].strip()

    reply = render.render_reply(facts, kept, language)
    if not kept:
        return result(reply, "fallback", "all_dropped", dropped)
    return result(
        reply, "llm" if not dropped else "partial", None, dropped, kept=kept
    )
