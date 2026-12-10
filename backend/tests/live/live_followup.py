"""
LIVE test of update_requirements (4a). Uses the real Gemini API.
14 calls, one every 5 seconds (stays under 15 requests per minute).
Run from the backend/ folder:  python -m tests.live.live_followup
"""

import time

from app.nlu.requirements import get_empty_requirements
from app.nlu.followup import update_requirements

PAUSE_SECONDS = 5


def start(**fields):
    req = get_empty_requirements()
    req.update(fields)
    return req


FAMILY = start(max_price=1500000, min_seats=5, usage=["family"])
NO_BUDGET = start(min_seats=5, usage=["family"])
TOYOTA = start(brand="Toyota", max_price=1500000, min_seats=5, usage=["family"])


def kept(r, **expected):
    """True when every given field has exactly the expected value."""
    return all(r[k] == v for k, v in expected.items())


# (name, starting requirements, message, check function)
CASES = [
    (
        "cheaper (EN) lowers budget ~15%",
        FAMILY,
        "make it cheaper",
        lambda r: 1250000 <= (r["max_price"] or 0) <= 1300000
        and kept(r, min_seats=5)
        and "family" in r["usage"],
    ),
    (
        "cheaper (AR) lowers budget",
        FAMILY,
        "عايزة أرخص شوية",
        lambda r: 1250000 <= (r["max_price"] or 0) <= 1350000
        and kept(r, min_seats=5)
        and "family" in r["usage"],
    ),
    (
        "cheaper with NO budget -> budget usage, price stays null",
        NO_BUDGET,
        "make it cheaper",
        lambda r: r["max_price"] is None
        and "budget" in r["usage"]
        and "family" in r["usage"],
    ),
    (
        "higher budget raises ~15%",
        FAMILY,
        "I can pay a bit more, higher budget",
        lambda r: 1650000 <= (r["max_price"] or 0) <= 1800000
        and kept(r, min_seats=5),
    ),
    (
        "explicit new budget replaces",
        FAMILY,
        "make my budget 2 million",
        lambda r: kept(r, max_price=2000000, min_seats=5),
    ),
    (
        "more spacious adds space, keeps family",
        FAMILY,
        "I want it more spacious",
        lambda r: set(r["usage"]) == {"family", "space"}
        and kept(r, max_price=1500000),
    ),
    (
        "safer (AR) adds safety",
        FAMILY,
        "عايزة عربية أكتر أماناً",
        lambda r: "safety" in r["usage"]
        and "family" in r["usage"]
        and kept(r, max_price=1500000),
    ),
    (
        "forget the brand -> brand null, rest kept",
        TOYOTA,
        "forget the brand, any brand is fine",
        lambda r: r["brand"] is None
        and kept(r, max_price=1500000, min_seats=5),
    ),
    (
        "no limit on price -> max_price null",
        FAMILY,
        "no limit on price",
        lambda r: r["max_price"] is None
        and kept(r, min_seats=5)
        and "family" in r["usage"],
    ),
    (
        "faster adds performance, keeps family",
        FAMILY,
        "I want something faster",
        lambda r: "performance" in r["usage"]
        and "family" in r["usage"]
        and kept(r, max_price=1500000, min_seats=5),
    ),
    (
        "more economical adds budget usage, price unchanged",
        FAMILY,
        "I want something more economical",
        lambda r: "budget" in r["usage"]
        and "family" in r["usage"]
        and kept(r, max_price=1500000, min_seats=5),
    ),
    (
        "more options raises budget ~15%",
        FAMILY,
        "show me more options",
        lambda r: 1650000 <= (r["max_price"] or 0) <= 1800000
        and kept(r, min_seats=5),
    ),
    (
        "a question changes nothing",
        FAMILY,
        "What is the trunk size of the Tucson?",
        lambda r: r == FAMILY,
    ),
    (
        "completely new search starts fresh",
        FAMILY,
        "Forget all that. I want a used BMW under 3 million",
        lambda r: kept(
            r,
            brand="BMW",
            condition="Used",
            max_price=3000000,
            min_seats=None,
            usage=[],
        ),
    ),
]


RETRIES = 3
RETRY_WAIT_SECONDS = 10


def run_case(before, message):
    """Call update_requirements; retry on network/API errors instead of crashing."""
    for attempt in range(1, RETRIES + 1):
        try:
            return update_requirements(before, message)
        except Exception as e:
            print(
                f"      network/API error ({type(e).__name__}), attempt {attempt}/{RETRIES}"
            )
            if attempt < RETRIES:
                time.sleep(RETRY_WAIT_SECONDS)
    return None


def main():
    passed = 0
    errors = 0
    for i, (name, before, message, check) in enumerate(CASES):
        after = run_case(before, message)
        if after is None:
            errors += 1
            print(
                f"ERROR {name}  (could not reach the API, not a test failure)"
            )
            if i < len(CASES) - 1:
                time.sleep(PAUSE_SECONDS)
            continue
        ok = bool(check(after))
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
        if not ok:
            changed = {
                k: (before[k], after[k]) for k in after if after[k] != before[k]
            }
            print(f"      message : {message}")
            print(f"      changed : {changed}  (old, new)")
        if i < len(CASES) - 1:
            time.sleep(PAUSE_SECONDS)
    print(f"\n{passed}/{len(CASES)} passed, {errors} network errors")


if __name__ == "__main__":
    main()
