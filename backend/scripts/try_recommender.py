"""Prints the recommender's result for every case in tests/test_cases.py.

A quick manual look at the ranking, with no LLM calls. Run from the
``backend/`` folder::

    python -m scripts.try_recommender
"""

from app.recommendation import recommender
from tests import test_cases


def main() -> None:
    """Runs the recommender on every test case and prints the tables."""
    for case in test_cases.TEST_CASES:
        print("\n" + "=" * 70)
        print(f"#{case['id']}: {case['request']}")
        result = recommender.recommend(case["expected"])
        if result.empty:
            print("NO CARS FOUND")
        else:
            print(result.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
