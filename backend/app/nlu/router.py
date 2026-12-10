"""Decides what to do with a message: rules first, the LLM only if unsure.

1. The keyword rules in intent_rules.py decide first. They are free and
   instant.
2. If the rules are unsure (nothing matched, or the message matches both a
   question rule and a search/refine rule), ONE LLM call decides instead.
3. Whatever the LLM says is checked in code. If the LLM fails or answers with
   something invalid, we fall back to the rule-based action. Nothing crashes.

Cost: 0 LLM calls for most messages, 1 call when the rules are unsure.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

import json
import re

from app.llm import safe_call
from app.nlu import intent_rules

VALID_INTENTS = {
    "search",
    "refine",
    "question",
    "compare",
    "smalltalk",
    "clarify",
}
MAX_REPLY_CHARS = 300


def build_prompt(message, state):
    """Builds the prompt that asks the LLM to classify a message.

    Args:
        message: What the user typed.
        state: The conversation state.

    Returns:
        The prompt text.
    """
    active = intent_rules.has_active_search(state)
    shown = len(state.get("last_results") or [])
    requirements = json.dumps(
        state.get("requirements") or {}, ensure_ascii=False
    )
    return f"""
You are the router of a car recommendation chatbot for the Egyptian market.
Decide what the user's latest message is.

Return ONLY a JSON object: {{"intent": "<one of the intents>", "reply": null}}

Intents:
- "search": the user describes a car they want (budget, brand, body type, seats, usage...) as a NEW search.
- "refine": the user changes or adds to the CURRENT search ("cheaper", "only SUVs", "actually diesel").
- "question": the user asks a fact about one specific car, a car shown earlier, or the shown cars ("which one is the cheapest?").
- "compare": the user wants the shown cars compared.
- "smalltalk": greeting, thanks, or chat that is not about choosing a car.
- "clarify": you cannot tell what the user wants.

Context:
- Active search: {"yes" if active else "no"}
- Cars shown so far: {shown}
- Current requirements: {requirements if active else "none"}

Rules:
- "refine" is only possible when there is an active search.
- "compare" is only possible when at least 2 cars were shown.
- For "smalltalk" and "clarify" ONLY, write a short friendly reply in "reply".
  Use the SAME language as the user message: an English message gets an English reply,
  an Arabic message gets an Arabic reply. For "clarify" the reply is ONE short question.
  The reply must not mention any car, price, number, or specification.
- For every other intent, "reply" must be null.

User message:
{message}
"""


def _parse(text):
    """Reads the model's JSON answer. Returns a dict, or None if unreadable."""
    if not text:
        return None
    text = re.sub(
        r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE
    ).strip()
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _fix_intent_for_state(intent, state):
    """Makes the LLM's intent consistent with the real state.

    The LLM is never trusted blindly: "refine" needs an active search and
    "compare" needs at least two shown cars.
    """
    active = intent_rules.has_active_search(state)
    shown = len(state.get("last_results") or [])
    if intent == "refine" and not active:
        return "search"  # nothing to refine yet: treat it as a first search
    if intent == "search" and active:
        return "refine"  # update_requirements decides: tweak or fresh start
    if intent == "compare" and shown < 2:
        return "clarify"
    return intent


def _has_arabic(text):
    """Returns True if the text contains Arabic letters."""
    return bool(re.search(r"[\u0600-\u06FF]", text))


def _has_latin(text):
    """Returns True if the text contains Latin letters."""
    return bool(re.search(r"[A-Za-z]", text))


def _same_language(message, reply):
    """Checks that a reply is written in the language of the message.

    An Arabic-only message needs an Arabic reply; a Latin-only message needs a
    reply without Arabic letters. A message that mixes both accepts either.
    """
    if _has_arabic(message) and not _has_latin(message):
        return _has_arabic(reply)
    if _has_latin(message) and not _has_arabic(message):
        return not _has_arabic(reply)
    return True


def _clean_reply(intent, reply, message=""):
    """Keeps an LLM reply only for smalltalk/clarify, and only if it is safe.

    A reply is dropped when it is too long, contains digits (they could be an
    invented price or spec) or is in the wrong language.
    """
    if intent not in ("smalltalk", "clarify"):
        return None
    if not isinstance(reply, str):
        return None
    reply = reply.strip()
    if not reply or len(reply) > MAX_REPLY_CHARS:
        return None
    if re.search(
        r"\d", reply
    ):  # no digits: they could be an invented price or spec
        return None
    if not _same_language(message, reply):
        return None  # wrong language: the caller uses its own template
    return reply


def route_message(message, state, llm=safe_call.safe_call_llm):
    """Decides what to do with a message.

    Args:
        message: What the user typed.
        state: The conversation state.
        llm: Function that sends a prompt to the LLM and returns its text, or
            None on failure. Replaceable for tests.

    Returns:
        A dict ``{"action", "reply", "used_llm", "llm_failed"}``. ``action`` is
        one of ``search``, ``refine``, ``question``, ``compare``, ``smalltalk``
        or ``clarify``. ``reply`` is only set for smalltalk/clarify decided by
        the LLM, otherwise None.
    """
    state = state or {}
    rule_action = intent_rules.decide_action(message, state)

    if not intent_rules.is_uncertain(message, state):
        return {
            "action": rule_action,
            "reply": None,
            "used_llm": False,
            "llm_failed": False,
        }

    data = _parse(llm(build_prompt(message, state)))
    intent = data.get("intent") if data else None
    if intent not in VALID_INTENTS:
        # LLM unreachable or invalid answer: use the rules, do not crash
        return {
            "action": rule_action,
            "reply": None,
            "used_llm": True,
            "llm_failed": True,
        }

    intent = _fix_intent_for_state(intent, state)
    return {
        "action": intent,
        "reply": _clean_reply(intent, data.get("reply"), message),
        "used_llm": True,
        "llm_failed": False,
    }
