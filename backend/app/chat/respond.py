"""The single function the backend calls for every user message.

``respond(state, message)``:

    state: ``{"requirements": {...}, "last_results": [car_id, ...]}``
        (``{}`` or None for a new chat).
    message: What the user typed (English or Arabic).

It returns a dict:

    reply: Text to show (same language as the message).
    cars: Full dataset rows, each with ``over_budget_pct``, for the cards.
        Filled for a search, a refinement and a comparison; empty for
        questions and small talk.
    requirements: The requirements after this message.
    state: The new state. Send it back with the next message. The input is
        never modified.
    meta: ``{"action", "language", "llm_calls", "router_used_llm",
        "source", "error"}``. ``action`` is one of search, refine, question,
        compare, smalltalk, clarify. ``error`` is None, or the text of an
        error that was caught (the reply is then a polite "connection
        problem" message and the state is left unchanged).

What happens to a message:

    rules (nlu/intent_rules.py): decide the action; when unsure, ONE LLM
        call decides (nlu/router.py).
    search: extractor (1 call) -> recommender -> explanation (1 call).
    refine: update_requirements (1) -> recommender -> explanation (1 call).
    question / compare: answers from the dataset
        (answering/answer.py): 0 or 1 call.
    smalltalk / clarify: fixed bilingual replies (answering/replies.py).

A normal message costs at most 2 LLM calls; an unsure one at most 3. The
free tier's 15 per minute is protected by the limiter in llm/safe_call.py.
"""

import copy
import json
from typing import Any, Callable, Optional

from app.answering import answer
from app.answering import explain
from app.answering import grounding
from app.answering import replies
from app.catalog import retrieval
from app.llm import safe_call
from app.nlu import extractor
from app.nlu import followup
from app.nlu import intent_rules
from app.nlu import router
from app.recommendation import recommender


def new_state() -> dict[str, Any]:
    """Returns the state of a brand-new conversation."""
    return {"requirements": {}, "last_results": []}


def _default_extract(message: str) -> dict:
    """Extracts requirements from a first message, rate limited."""
    safe_call.LIMITER.wait()
    return extractor.extract_requirements(message)


def _default_update(previous: dict, message: str) -> dict:
    """Updates requirements from a follow-up message, rate limited."""
    safe_call.LIMITER.wait()
    return followup.update_requirements(previous, message)


def build_card_rows(car_ids: list[int], requirements: dict) -> list[dict]:
    """Returns the full rows for the cards.

    Each row gets ``over_budget_pct``: how far over the budget the car is
    (0 when it is not).

    Args:
        car_ids: Dataset ids of the cars to show.
        requirements: The requirements of the current search.

    Returns:
        One dict per car, in the same order as ``car_ids``.
    """
    max_price = (requirements or {}).get("max_price")
    rows = retrieval.get_rows(car_ids)
    for row in rows:
        pct = 0.0
        if max_price and row["price_egp"] > max_price:
            pct = round((row["price_egp"] - max_price) / max_price * 100, 1)
            if pct > recommender.BUDGET_FLEX * 100:
                # The recommender never shows cars further over than this.
                pct = 0.0
        row["over_budget_pct"] = pct
    return rows


def _same(first: Any, second: Any) -> bool:
    """Returns True if two JSON-like values are equal."""
    return json.dumps(first, sort_keys=True, default=str) == json.dumps(
        second, sort_keys=True, default=str
    )


def respond(
    state: Optional[dict],
    message: str,
    *,
    llm: Callable[[str], Optional[str]] = safe_call.safe_call_llm,
    extract: Callable[[str], dict] = _default_extract,
    update: Callable[[dict, str], dict] = _default_update,
) -> dict[str, Any]:
    """Handles one user message. See the module docstring.

    Args:
        state: The conversation state, or None/{} for a new chat.
        message: What the user typed.
        llm: Sends a prompt to the LLM and returns its text. Tests replace
            it.
        extract: Extracts requirements from a message. Tests replace it.
        update: Updates requirements from a follow-up. Tests replace it.

    Returns:
        A dict with ``reply``, ``cars``, ``requirements``, ``state`` and
        ``meta``.
    """
    state = copy.deepcopy(state) if state else new_state()
    state.setdefault("requirements", {})
    state.setdefault("last_results", [])
    language = grounding.detect_language(message or "")
    meta = {
        "action": None,
        "language": language,
        "llm_calls": 0,
        "router_used_llm": False,
        "source": None,
        "error": None,
    }

    def counted_llm(prompt):
        meta["llm_calls"] += 1
        return llm(prompt)

    def counted(function):
        def wrapper(*args):
            meta["llm_calls"] += 1
            return function(*args)

        return wrapper

    def result(reply, cars=None, new=None):
        new = state if new is None else new
        return {
            "reply": reply,
            "cars": cars or [],
            "requirements": new["requirements"],
            "state": new,
            "meta": meta,
        }

    def recommend_and_explain(requirements):
        results = recommender.recommend(requirements)
        explained = explain.explain_recommendations(
            requirements, results, language, llm=counted_llm
        )
        ids = results.car_id.tolist() if len(results) else []
        meta["source"] = explained["source"]
        new = {
            "requirements": requirements,
            "last_results": [int(car_id) for car_id in ids],
        }
        cards = build_card_rows(new["last_results"], requirements)
        return result(explained["reply"], cards, new)

    try:
        if not (message or "").strip():
            meta["action"] = "clarify"
            return result(replies.clarify(language))

        route = router.route_message(message, state, llm=counted_llm)
        action = meta["action"] = route["action"]
        meta["router_used_llm"] = route["used_llm"]

        if action in ("smalltalk", "clarify"):
            meta["source"] = "llm" if route["reply"] else "template"
            template = (
                replies.smalltalk if action == "smalltalk" else replies.clarify
            )
            return result(route["reply"] or template(language))

        if action == "question":
            reply = answer.answer_question(
                message, state, language, llm=counted_llm
            )
            meta["source"] = reply["source"]
            return result(reply["reply"])

        if action == "compare":
            reply = answer.compare_reply(message, state, language)
            meta["source"] = reply["source"]
            cards = build_card_rows(reply["car_ids"], state["requirements"])
            return result(reply["reply"], cards)

        if action == "search":
            requirements = counted(extract)(message)
        else:  # refine
            previous = state["requirements"]
            requirements = counted(update)(previous, message)
            if _same(requirements, previous):
                meta["source"] = "template"
                return result(replies.nothing_changed(language))

        if not intent_rules.has_usable_requirements(requirements):
            meta["source"] = "template"
            return result(replies.ask_more_info(language))
        return recommend_and_explain(requirements)

    except Exception as error:  # pylint: disable=broad-except
        # A dropped connection, or a bug: answer politely, keep the state.
        meta["error"] = f"{type(error).__name__}: {error}"
        meta["source"] = "template"
        return {
            "reply": replies.connection_error(language),
            "cars": [],
            "requirements": state["requirements"],
            "state": state,
            "meta": meta,
        }
