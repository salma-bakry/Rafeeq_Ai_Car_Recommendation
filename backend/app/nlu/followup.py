"""Updates the requirements when the user refines the current search.

This is the second "understanding" step: one Gemini call that receives the
current requirements plus the new message ("make it cheaper", "forget the
brand", "start over") and returns the complete new requirements.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long

import json

from app.llm import gemini_client
from app.nlu import requirements as requirements_lib


def update_requirements(previous: dict, message: str) -> dict:
    """Updates existing car requirements using a follow-up message.

    Args:
        previous: The requirements of the current search.
        message: The user's follow-up message.

    Returns:
        A complete, normalized requirements dictionary. If Gemini's answer
        cannot be read, the previous requirements are kept.
    """

    prompt = f"""
You are updating the requirements of a car recommendation conversation
for the Egyptian market.

CURRENT REQUIREMENTS:
{json.dumps(previous, ensure_ascii=False)}

NEW USER MESSAGE:
{message}

Return ONLY a valid JSON object containing exactly these fields:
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

IMPORTANT RULES:

1. Start with the CURRENT REQUIREMENTS.
2. Change only what the NEW USER MESSAGE changes.
3. Preserve every unrelated existing requirement.
4. A new explicit value replaces the old value.
   Example: "Make my budget 2 million" replaces the old max_price.
5. Only a request about the PRICE of the car ("cheaper", "more affordable", "أرخص")
   changes max_price. Words about fuel saving or running costs ("economical",
   "fuel efficient", "توفير البنزين") do NOT change max_price (see rule 7).
   For a price request:
   - If max_price exists, reduce it by approximately 15%.
   - Round to the nearest 50,000 EGP.
   - If max_price is null, keep it null and add "budget" to usage.
6. "Higher budget" or "more options":
   - If max_price exists, increase it by approximately 15%.
   - Round to the nearest 50,000 EGP.
7. Add usage preferences without removing existing ones.
   - More spacious / مساحة أكبر: add "space".
   - Safer / أمان أكثر: add "safety".
   - Faster / أداء أقوى: add "performance".
   - More economical / lower fuel consumption / توفير البنزين: add "budget" to usage.
    Do NOT change max_price for this.
8. "Forget the brand" or "no brand preference":
   set brand to null.
   Apply the same rule to other fields when the user asks to remove them.
9. If the user asks a question about a car without changing requirements,
   return the CURRENT REQUIREMENTS unchanged.
10. If the user explicitly starts a completely different search
    (for example "forget all that", "start over", "نبدأ من جديد"),
    discard ALL old requirements. Every field that the NEW USER MESSAGE
    does not mention must be null, and usage must be [].
    Do not keep seats, budget, brand, or anything else from before.
12. Use only the allowed values:
    - brand: Suzuki, Kia, Hyundai, Toyota, Nissan, Chevrolet, Renault,
      Skoda, MG, Chery, BYD, Geely, Haval, Jetour, Peugeot, Mitsubishi,
      Changan, Jaecoo, DFSK, Lada, Fiat, Ford, Volkswagen, BMW, Audi,
      Mercedes-Benz
    - body_type: Sedan, SUV, Hatchback, Crossover, MPV, Pickup
    - transmission: Automatic, Manual
    - condition: New, Used
    - fuel_type: Petrol, Diesel, Hybrid, Electric, Plug-in Hybrid
    - usage: family, city, highway, budget, performance, safety, space

Do not invent requirements.
Prices must be numeric values in EGP.
Use null for missing values and [] for empty usage.
"""

    response = gemini_client.call_llm(prompt)

    try:
        updated = json.loads(response.text)
        if not isinstance(updated, dict):
            updated = previous
    except (json.JSONDecodeError, TypeError):
        updated = previous

    return requirements_lib.normalize_requirements(updated)
