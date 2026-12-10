"""
Routing tests with natural sentences (no API calls, runs instantly).
Run from the project root:  python -m unittest tests.test_routing_natural -v
Each case lists the actions that are acceptable. A failure means the message
would be sent to the wrong handler.
"""

import unittest

from app.nlu.intent_rules import decide_action

NO_STATE = {}
HAS_STATE = {
    "requirements": {"max_price": 1500000, "min_seats": 5, "usage": ["family"]},
    "last_results": [101, 102, 103],
}

# (message, state, acceptable actions)
CASES = [
    # --- first messages (no state) ---
    ("I need a Toyota under 1.5 million", NO_STATE, {"search"}),
    ("What is a good car under 1 million?", NO_STATE, {"search"}),
    ("Which car is best for a family of 5?", NO_STATE, {"search"}),
    (
        "I need a car, what do you recommend for 1.2 million?",
        NO_STATE,
        {"search"},
    ),
    ("Toyota under 1M", NO_STATE, {"search"}),
    ("200k budget", NO_STATE, {"search"}),
    ("1.5 million, 5 seats", NO_STATE, {"search"}),
    ("عايز تويوتا كامري", NO_STATE, {"search"}),
    ("عايز عربية بحدود مليون", NO_STATE, {"search"}),
    ("Hi, can you help me choose a car?", NO_STATE, {"search", "clarify"}),
    ("hi", NO_STATE, {"smalltalk"}),
    ("thanks!", NO_STATE, {"smalltalk"}),
    ("Make it cheaper", NO_STATE, {"clarify"}),
    ("Compare the first two cars", NO_STATE, {"clarify"}),
    # --- follow-ups (a search already exists) ---
    ("Make it cheaper", HAS_STATE, {"refine"}),
    ("I need more space", HAS_STATE, {"refine"}),
    ("I need a bigger trunk", HAS_STATE, {"refine"}),
    ("I want something more economical", HAS_STATE, {"refine"}),
    ("Show me only Toyota", HAS_STATE, {"refine"}),
    ("Only automatic please", HAS_STATE, {"refine"}),
    ("عايزة مساحة أكبر", HAS_STATE, {"refine"}),
    ("I want a Hyundai under 2 million", HAS_STATE, {"search", "refine"}),
    # --- questions and comparisons ---
    ("What is the trunk size of the Tucson?", HAS_STATE, {"question"}),
    ("How much is the second one?", HAS_STATE, {"question"}),
    ("Is the first one automatic?", HAS_STATE, {"question"}),
    ("سعر التانية كام", HAS_STATE, {"question"}),
    ("Compare the first two", HAS_STATE, {"compare"}),
    ("Show me the first two side by side", HAS_STATE, {"compare"}),
    ("اعرضلي الأولى والتانية جنب بعض", HAS_STATE, {"compare"}),
    ("قارن أول عربيتين", HAS_STATE, {"compare"}),
]


class TestRoutingNatural(unittest.TestCase):
    def test_routing(self):
        for message, state, acceptable in CASES:
            with self.subTest(message=message, has_state=bool(state)):
                got = decide_action(message, state)
                self.assertIn(got, acceptable)


if __name__ == "__main__":
    unittest.main()
