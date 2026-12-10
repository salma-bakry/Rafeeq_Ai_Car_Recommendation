"""
LIVE multi-turn test of respond() with real Gemini: English and Arabic conversations plus the edge
cases of the handoff. About 14 LLM calls; the rate limiter keeps it under 15 per minute, so it can
take 1-2 minutes.   Run from the backend/ folder:   python -m tests.live.live_conversation

Every turn checks: the action, no error, the reply is in the language of the message, at most 3 LLM
calls, and (for searches) that the reply is grounded in the dataset rows.
"""

from app.answering.facts import build_facts
from app.answering.grounding import check_against_facts, detect_language
from app.recommendation.recommender import recommend
from app.chat.respond import respond
from app.catalog.retrieval import get_rows

RESPOND = respond


def price_of(state, position):
    return get_rows([state["last_results"][position - 1]])[0]["price_egp"]


# Each turn: (message, expected action, check(out, state_before) -> list of problems)
def search_ok(out, before):
    problems = []
    if not out["cars"]:
        problems.append("no cars returned")
    facts = build_facts(out["requirements"], recommend(out["requirements"]))
    if not check_against_facts(out["reply"], facts)["ok"]:
        problems.append(
            f"reply is not grounded: {check_against_facts(out['reply'], facts)}"
        )
    return problems


def family_search(out, before):
    problems = search_ok(out, before)
    r = out["requirements"]
    if r.get("max_price") != 1_500_000:
        problems.append(
            f"max_price should be 1,500,000, got {r.get('max_price')}"
        )
    if "family" not in (r.get("usage") or []):
        problems.append(f"usage should contain family, got {r.get('usage')}")
    return problems


def cheaper(out, before):
    problems = search_ok(out, before)
    price = out["requirements"].get("max_price")
    if not price or not 1_200_000 <= price <= 1_400_000:
        problems.append(
            f"max_price should drop about 15% from 1,500,000, got {price}"
        )
    if out["requirements"].get("usage") != before["requirements"].get("usage"):
        problems.append("usage changed but should not have")
    return problems


def price_answer(out, before):
    problems = []
    price = price_of(before, 2)
    if f"{price:,}" not in out["reply"]:
        problems.append(
            f"the price of the second car ({price:,}) is not in the reply"
        )
    if out["state"] != before:
        problems.append("the state changed after a question")
    return problems


def contains(*texts):
    return lambda out, before: [
        f"reply should contain {t!r}" for t in texts if t not in out["reply"]
    ]


def two_cars(out, before):
    return (
        []
        if len(out["cars"]) == 2
        else [f"expected 2 cars, got {len(out['cars'])}"]
    )


def no_cars(out, before):
    return [] if not out["cars"] else ["cars should be empty"]


CONVERSATIONS = {
    "English": [
        (
            "I need a family car under 1.5 million with 5 seats",
            "search",
            family_search,
        ),
        ("make it cheaper", "refine", cheaper),
        ("How much is the second one?", "question", price_answer),
        ("Which one is the cheapest?", "question", contains("cheapest")),
        ("Compare the first two", "compare", two_cars),
    ],
    "Arabic": [
        ("عايز عربية عائلية تحت مليون ونص", "search", family_search),
        ("خليها أرخص", "refine", cheaper),
        ("سعر التانية كام؟", "question", price_answer),
        ("قارن أول عربيتين", "compare", two_cars),
    ],
    "Edge cases (each starts a new chat)": [
        ("hi", "smalltalk", no_cars),
        ("Hi, can you help me choose a car?", "search", contains("budget")),
        (
            "I need a car under 200k",
            "search",
            contains("couldn't find", "200,000"),
        ),
        ("I want a BMW pickup", "search", contains("couldn't find")),
    ],
}


def main():
    passed = total = calls_total = worst = 0
    for name, turns in CONVERSATIONS.items():
        print("=" * 78 + f"\n{name}\n" + "=" * 78)
        state = {}
        for message, action, check in turns:
            if name.startswith("Edge"):
                state = {}
            out = RESPOND(state, message)
            meta = out["meta"]
            problems = list(check(out, state))
            if meta["action"] != action:
                problems.insert(
                    0, f"action should be {action}, got {meta['action']}"
                )
            if meta["error"]:
                problems.append(f"error: {meta['error']}")
            if detect_language(out["reply"]) != detect_language(message):
                problems.append(
                    "the reply is not in the language of the message"
                )
            if meta["llm_calls"] > 3:
                problems.append(
                    f"{meta['llm_calls']} LLM calls for one message"
                )
            total += 1
            passed += not problems
            calls_total += meta["llm_calls"]
            worst = max(worst, meta["llm_calls"])
            print(f"\nYou: {message}")
            print(
                f"{'PASS' if not problems else 'FAIL'} | action: {meta['action']} | LLM calls: "
                f"{meta['llm_calls']} | source: {meta['source']} | cars: {len(out['cars'])}"
            )
            for p in problems:
                print(f"   problem: {p}")
            reply = out["reply"]
            print("Bot:", reply if len(reply) < 700 else reply[:700] + " [...]")
            state = out["state"]

    print("\n" + "=" * 78)
    print(f"turns passed: {passed}/{total}")
    print(f"LLM calls: {calls_total} in total, at most {worst} for one message")


if __name__ == "__main__":
    main()
