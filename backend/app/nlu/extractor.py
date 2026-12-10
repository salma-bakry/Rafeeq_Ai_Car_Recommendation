"""Turns a free-text message (Arabic or English) into requirements.

This is the first of the two "understanding" steps. It makes one Gemini
call. The answer is cleaned by ``requirements.normalize_requirements``
before anyone else sees it.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

import json

from app.llm import gemini_client
from app.nlu import requirements as requirements_lib


def extract_requirements(message: str) -> dict:
    """Extracts car requirements from Arabic or English text with Gemini.

    Args:
        message: What the user typed.

    Returns:
        A normalized requirements dictionary (see ``requirements.py``). When
        Gemini answers with something that is not valid JSON, the result is
        an empty requirements dictionary.
    """

    prompt = f"""
You are a car recommendation assistant for the Egyptian market.

Extract the user's car requirements from the message below.

Return ONLY a valid JSON object with exactly these fields:

{{
    "max_price": null,
    "min_price": null,
    "min_seats": null,
    "brand": null,
    "body_type": null,
    "transmission": null,
    "condition": null,
    "fuel_type": null,
    "usage": []
}}

Rules:
- Understand both Arabic and English.
- Prices must be numbers in EGP, not strings. Convert Arabic digits too.
- Convert expressions like 900k to 900000, 1.5 million to 1500000, 800 ألف to 800000.
- max_price is the upper budget limit ("budget X", "up to X", "around X", "not more than X").
- min_price is the lower budget limit ("between A and B" gives min_price A and max_price B).
- min_seats is the number of people the car must carry ("family of 5" gives 5, "7-seater" gives 7).
- brand must be one of: Suzuki, Kia, Hyundai, Toyota, Nissan, Chevrolet, Renault, Skoda, MG, Chery,
  BYD, Geely, Haval, Jetour, Peugeot, Mitsubishi, Changan, Jaecoo, DFSK, Lada, Fiat, Ford,
  Volkswagen, BMW, Audi, Mercedes-Benz. Brand names may be written in Arabic
  (تويوتا = Toyota, هيونداي = Hyundai, مرسيدس = Mercedes-Benz, نيسان = Nissan, كيا = Kia).
  Return the English name from the list. Use null if no brand is mentioned or the brand is not in the list.
- body_type must be one of: Sedan, SUV, Hatchback, Crossover, MPV, Pickup.
- transmission must be Automatic or Manual, and only if the user requires it.
  "manual is fine" or "any transmission" is NOT a requirement, so use null.
- condition must be New or Used. (مستعملة = Used, جديدة / زيرو = New)
- fuel_type must be one of: Petrol, Diesel, Hybrid, Electric, Plug-in Hybrid.
  A hybrid with no charging means Hybrid.
  Only set fuel_type if the user names a fuel or engine type. Words like "fuel efficient",
  "saving fuel" or "low fuel consumption" do NOT mean Petrol, so use null for those.
- Use null when information is not mentioned.
- Do not guess requirements that the user did not mention.
- usage must be a list containing only:
  family, city, highway, budget, performance, safety, space.
- If the user mentions a family or family needs, include "family".
- If the user mentions city driving, include "city".
- If the user mentions highway driving or long trips, include "highway".
- If the user mentions safety, include "safety".
- If the user mentions spaciousness or needing extra space, include "space".
- If the user mentions speed or sporty performance, include "performance".
- Include "budget" in usage when the user clearly prefers lower costs,
  either through a cheaper purchase price or lower running costs.
  Examples: cheap, affordable, low budget, saving money, saving fuel,
  fuel-efficient, economical, رخيصة، اقتصادية، توفير البنزين، تقليل مصاريف التشغيل.
- Do NOT include "budget" just because the user mentions a price,
  budget amount, maximum price, or price range.

User message:
{message}
"""

    response = gemini_client.call_llm(prompt)

    try:
        extracted = json.loads(response.text)
        if not isinstance(extracted, dict):
            extracted = {}
    except (json.JSONDecodeError, TypeError):
        extracted = {}

    return requirements_lib.normalize_requirements(extracted)
