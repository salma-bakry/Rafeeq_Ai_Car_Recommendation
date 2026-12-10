"""
LIVE test of explain_recommendations (real Gemini). 8 scenarios = 8 calls, one every 5 seconds.
Run from the backend/ folder:   python -m tests.live.live_explain

What it measures, per scenario and in total:
  grounded    the FINAL reply (Python parts + kept LLM texts) has no invented number. Must be all.
  texts kept  how many of the per-car texts Gemini wrote passed every check. Dropped texts are
              listed with the reason. A low number means the prompt needs work.
  repetition  how similar the kept texts are to each other (0 = all different, 1 = identical).
              Your complaint was "the same thing for every car": above ~0.35 is a warning.
"""

import re
import time
from itertools import combinations

from app.answering.explain import explain_recommendations
from app.answering.facts import build_facts
from app.answering.grounding import check_against_facts
from app.llm.safe_call import safe_call_llm
from app.recommendation.recommender import recommend

LLM = safe_call_llm
PAUSE_SECONDS = 5

SCENARIOS = [
    (
        "family, 1.5M, one car over budget (EN)",
        {"max_price": 1_500_000, "min_seats": 5, "usage": ["family"]},
        "en",
    ),
    (
        "family, 1.5M, one car over budget (AR)",
        {"max_price": 1_500_000, "min_seats": 5, "usage": ["family"]},
        "ar",
    ),
    (
        "family, 3M, nothing over budget (EN)",
        {"max_price": 3_000_000, "usage": ["family"]},
        "en",
    ),
    (
        "performance, 2M, all electric (EN)",
        {"max_price": 2_000_000, "usage": ["performance"]},
        "en",
    ),
    (
        "used cars under 600k (AR)",
        {"max_price": 600_000, "condition": "Used", "usage": ["budget"]},
        "ar",
    ),
    ("BMW only (EN)", {"brand": "BMW"}, "en"),
    (
        "no budget, 5 seats, family (AR)",
        {"min_seats": 5, "usage": ["family"]},
        "ar",
    ),
    (
        "budget + city under 800k (EN)",
        {"max_price": 800_000, "usage": ["budget", "city"]},
        "en",
    ),
]


def _words(text):
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) >= 3}


def repetition(texts):
    """Average word overlap (Jaccard) between every pair of texts. 0 = different, 1 = identical."""
    pairs = list(combinations([_words(t) for t in texts], 2))
    if not pairs:
        return 0.0
    return sum(len(a & b) / len(a | b) for a, b in pairs if a | b) / len(pairs)


def main():
    grounded = kept_total = texts_total = 0
    reasons, repetitions = {}, []
    for i, (name, req, language) in enumerate(SCENARIOS):
        results = recommend(req)
        out = explain_recommendations(req, results, language, llm=LLM)
        facts = build_facts(req, results)
        ok = check_against_facts(out["reply"], facts)["ok"]
        grounded += ok
        n = len(facts["cars"])
        texts_total += n
        kept_total += len(out["kept"])
        rep = repetition(list(out["kept"].values()))
        if len(out["kept"]) >= 2:
            repetitions.append(rep)
        for d in out["dropped"].values():
            reasons[d["reason"]] = reasons.get(d["reason"], 0) + 1

        print("=" * 78)
        print(f"{name}   [{n} cars]")
        print(
            f"grounded: {'yes' if ok else 'NO  <-- BUG'} | source: {out['source']}"
            + (f" | reason: {out['reason']}" if out["reason"] else "")
            + f" | texts kept: {len(out['kept'])}/{n} | repetition: {rep:.2f}"
        )
        if out.get("raw_preview"):
            print(
                f"   Gemini's raw answer started with: {out['raw_preview']!r}"
            )
        for position, d in out["dropped"].items():
            detail = {
                k: v
                for k, v in (d["problems"] or {}).items()
                if v and k != "ok"
            }
            print(f"   dropped car {position}: {d['reason']} {detail or ''}")
        print("-" * 78)
        print(out["reply"])
        if i < len(SCENARIOS) - 1:
            time.sleep(PAUSE_SECONDS)

    print("\n" + "=" * 78)
    print(
        f"grounded final replies : {grounded}/{len(SCENARIOS)}   (must be all)"
    )
    print(f"per-car texts kept     : {kept_total}/{texts_total}")
    if reasons:
        print(f"texts dropped, reasons : {reasons}")
    if repetitions:
        print(
            f"average repetition     : {sum(repetitions) / len(repetitions):.2f}   (warning above ~0.35)"
        )


if __name__ == "__main__":
    main()
