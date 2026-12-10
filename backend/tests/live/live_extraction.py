"""LIVE test of the requirements extractor with the real Gemini API.

Runs every case of ``tests/test_cases.py`` and prints the fields that do
not match. Uses one request per case, with a pause to stay under the free
tier's 15 requests per minute. Run from the ``backend/`` folder::

    python -m tests.live.live_extraction
"""

import time

from app.nlu import extractor
from tests import test_cases

FILTERS = [
    "max_price",
    "min_price",
    "min_seats",
    "brand",
    "body_type",
    "transmission",
    "condition",
    "fuel_type",
]
PAUSE_SECONDS = 5


def main() -> None:
    """Runs the extractor on every case and prints the accuracy."""
    right = total = usage_right = 0

    for case in test_cases.TEST_CASES:
        got = extractor.extract_requirements(case["request"])
        expected = case["expected"]
        print(f"\n#{case['id']}: {case['request']}")

        for field in FILTERS:
            total += 1
            # A missing expected field means "should be None".
            if got.get(field) == expected.get(field):
                right += 1
            else:
                print(
                    f"   MISMATCH {field}: expected {expected.get(field)}, "
                    f"got {got.get(field)}"
                )

        expected_usage = set(expected.get("usage", []))
        got_usage = set(got["usage"])
        if expected_usage == got_usage:
            usage_right += 1
        else:
            print(
                f"   USAGE: expected {sorted(expected_usage)}, "
                f"got {sorted(got_usage)}"
            )

        time.sleep(PAUSE_SECONDS)

    print(f"\nFilter fields correct: {right}/{total} ({right / total:.0%})")
    count = len(test_cases.TEST_CASES)
    print(f"Usage exactly right:   {usage_right}/{count}")


if __name__ == "__main__":
    main()
