import sys
sys.path.append("test")
from tests.test_cases import TEST_CASES
from src.recommender import recommend

for case in TEST_CASES:
    print("\n" + "=" * 70)
    print(f"#{case['id']}: {case['request']}")
    result = recommend(case["expected"])
    if result.empty:
        print("NO CARS FOUND")
    else:
        print(result.round(2).to_string(index=False))