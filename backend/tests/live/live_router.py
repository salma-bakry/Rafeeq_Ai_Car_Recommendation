"""
LIVE test of the LLM fallback (real Gemini). Only messages the keyword rules are unsure about.
Uses up to 8 calls, one every 5 seconds.   Run:  python -m tests.live.live_router
"""

import time

from app.nlu.intent_rules import is_uncertain
from app.llm.safe_call import safe_call_llm
from app.nlu.router import route_message

LLM = safe_call_llm
PAUSE_SECONDS = 5

NO_STATE = {}
HAS_STATE = {
    "requirements": {"max_price": 1500000, "min_seats": 5, "usage": ["family"]},
    "last_results": [101, 102, 103],
}

# (message, state, acceptable actions)
CASES = [
    ("Is the first one a good car?", HAS_STATE, {"question"}),
    ("Make the first one cheaper", HAS_STATE, {"refine"}),
    ("I want the second one's price", HAS_STATE, {"question"}),
    (
        "Which car is best, the first one or the second one?",
        HAS_STATE,
        {"question", "compare"},
    ),
    ("how are you doing today?", NO_STATE, {"smalltalk"}),
    ("إزيك عامل إيه", NO_STATE, {"smalltalk"}),
    ("what can you do?", NO_STATE, {"smalltalk", "clarify"}),
    ("I don't know", NO_STATE, {"clarify", "smalltalk"}),
]


def main():
    passed = errors = 0
    for i, (message, state, acceptable) in enumerate(CASES):
        assert is_uncertain(
            message, state
        ), f"rules are not unsure about: {message}"
        result = route_message(message, state, llm=LLM)
        if result["llm_failed"]:
            errors += 1
            print(f"ERROR {message!r}  (API unreachable or invalid answer)")
        else:
            ok = result["action"] in acceptable
            passed += ok
            print(
                f"{'PASS' if ok else 'FAIL'}  {message!r} -> {result['action']}"
            )
            if result["reply"]:
                print(f"      reply: {result['reply']}")
            elif result["action"] in ("smalltalk", "clarify"):
                print(
                    "      (no reply kept: wrong language or unsafe; the caller uses its own template)"
                )
            if not ok:
                print(f"      expected one of: {sorted(acceptable)}")
        if i < len(CASES) - 1:
            time.sleep(PAUSE_SECONDS)
    print(f"\n{passed}/{len(CASES)} passed, {errors} errors")


if __name__ == "__main__":
    main()
