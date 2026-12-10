"""
LIVE test of answer_question / compare_reply with real Gemini. 12 questions = 12 calls, 5 s apart.
Run from the backend/ folder:   python -m tests.live.live_qa

For each question it prints the answer and checks two things:
  grounded   the key fact from data/cars_clean.csv is in the answer (written by hand below)
  source     "llm" = Gemini's own answer passed every check; "fallback" = the Python answer was used
"""

import time

from app.answering.answer import answer_question, compare_reply
from app.llm.safe_call import safe_call_llm

LLM = safe_call_llm
PAUSE_SECONDS = 5
SHOWN = {
    "requirements": {"max_price": 1_500_000, "usage": ["family"]},
    "last_results": [28, 35, 282],
}

# (question, language, state, texts that MUST appear in the answer)
QUESTIONS = [
    ("What is the trunk size of the Tucson?", "en", {}, ["539"]),
    ("How many seats does the Tucson have?", "en", {}, ["5"]),
    ("What is the trunk capacity of the Sportage?", "en", {}, ["543"]),
    ("Is the Hilux a pickup?", "en", {}, ["pickup"]),
    ("Is the Atto 3 electric?", "en", {}, ["electric"]),
    ("How many airbags does the Corolla have?", "en", {}, ["4", "7"]),
    ("What fuel does the Corolla use?", "en", {}, ["hybrid", "petrol"]),
    (
        "How much does maintenance cost for the Tucson?",
        "en",
        {},
        ["don't have"],
    ),
    ("سعة شنطة كورولا كروس كام؟", "ar", {}, ["487"]),
    ("كام مقعد في الاكسباندر؟", "ar", {}, ["7"]),
    ("How much is the second one?", "en", SHOWN, ["2,"]),
]


def main():
    passed = llm_used = 0
    total = len(QUESTIONS) + 1
    for i, (question, language, state, must) in enumerate(QUESTIONS):
        out = answer_question(question, state, language, llm=LLM)
        ok = all(m.lower() in out["reply"].lower() for m in must)
        passed += ok
        llm_used += out["source"] == "llm"
        print("=" * 78)
        print(f"{question}   [{language}]")
        print(
            f"{'PASS' if ok else 'FAIL'} | source: {out['source']}"
            + (f" | reason: {out['reason']}" if out["reason"] else "")
            + f" | llm calls: {out['llm_calls']}"
        )
        print("-" * 78)
        print(out["reply"])
        time.sleep(PAUSE_SECONDS)

    out = compare_reply("Compare the first two", SHOWN, "en")
    ok = "At a glance" in out["reply"] and out["llm_calls"] == 0
    passed += ok
    print("=" * 78)
    print("Compare the first two   [en]")
    print(
        f"{'PASS' if ok else 'FAIL'} | source: {out['source']} | llm calls: {out['llm_calls']}"
    )
    print("-" * 78)
    print(out["reply"])
    print("\n" + "=" * 78)
    print(f"passed: {passed}/{total}")
    print(
        f"answers written by Gemini that passed every check: {llm_used}/{len(QUESTIONS)}"
    )


if __name__ == "__main__":
    main()
