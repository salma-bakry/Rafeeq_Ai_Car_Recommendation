"""Fixed bilingual replies (no LLM, no numbers except where one is passed in).

Used when the chatbot needs to ask, clarify, or say that something is not
possible. Every function takes ``language`` (``"en"`` or ``"ar"``) and
returns the text in that language.
"""

# Long lines in this module are LLM prompt text, regular expressions or
# Arabic strings, which cannot be split without changing their meaning.
# pylint: disable=line-too-long


def _pick(language, en, ar):
    """Returns the Arabic text for ``ar`` and the English text otherwise."""
    return ar if language == "ar" else en


def ask_more_info(language):
    """Asks for a budget and passenger count."""
    return _pick(
        language,
        "Tell me a bit more so I can help: what is your budget, and how many people will "
        "usually ride in the car?",
        "قولي معلومة أو اتنين أساعدك بيهم: ميزانيتك كام، وغالبًا كام فرد هيركبوا العربية؟",
    )


def clarify(language):
    """Asks the user what they meant."""
    return _pick(
        language,
        "I'm not sure I understood. Would you like me to find a car for you, or tell you "
        "more about one of the cars I showed?",
        "مش متأكد إني فهمت قصدك. تحب أدورلك على عربية، ولا أقولك تفاصيل عن عربية من "
        "اللي وريتهالك؟",
    )


def smalltalk(language):
    """Greets the user and explains what the chatbot can do."""
    return _pick(
        language,
        "Hi! I can help you find a car in Egypt. Tell me your budget, how many seats you "
        "need, or the type of car you like.",
        "أهلًا! أقدر أساعدك تلاقي عربية في مصر. قولي ميزانيتك، أو محتاج كام مقعد، أو "
        "نوع العربية اللي بتحبه.",
    )


def connection_error(language):
    """Apologizes for a connection problem."""
    return _pick(
        language,
        "Sorry, I'm having trouble connecting right now. Please try again in a moment.",
        "آسف، في مشكلة في الاتصال دلوقتي. جرّب تاني بعد شوية.",
    )


def nothing_changed(language):
    """Says no change to the search was understood."""
    return _pick(
        language,
        "I didn't catch anything to change. What would you like to adjust: the budget, "
        "the seats, the brand, or the type of car?",
        "مفهمتش إيه اللي عايز تغيره. تحب تعدّل إيه: الميزانية، ولا المقاعد، ولا الماركة، "
        "ولا نوع العربية؟",
    )


def not_in_data(language):
    """Says the dataset does not contain the requested information."""
    return _pick(
        language,
        "I don't have that information in my data. I can tell you about a car's price, "
        "year, mileage, seats, trunk space, airbags, horsepower, fuel consumption, "
        "transmission and fuel type.",
        "معنديش المعلومة دي في بياناتي. أقدر أقولك عن سعر العربية وموديلها وممشاها "
        "ومقاعدها وشنطتها ووسايدها الهوائية وقوتها واستهلاكها وناقل الحركة ونوع الوقود.",
    )


def need_two_cars(language):
    """Says at least two cars are needed to compare."""
    return _pick(
        language,
        "I need at least two cars to compare. Ask me to find some cars first.",
        "محتاج عربيتين على الأقل عشان أقارن. خليني أدورلك على عربيات الأول.",
    )


def compare_intro(language):
    """Introduces a comparison."""
    return _pick(language, "Here is the comparison:", "دي المقارنة:")


def next_step(language):
    """Offers to compare the car or find similar ones."""
    return _pick(
        language,
        "Would you like me to compare it with another car, or find similar ones?",
        "تحب أقارنها بعربية تانية أو أدور على عربيات شبهها؟",
    )


def which_car(language, kind, brand=None, models=None, shown=0):
    """Asks which car the user means.

    Args:
        language: ``"en"`` or ``"ar"``.
        kind: ``brand_only``, ``not_found``, ``no_results`` or
            ``out_of_range``.
        brand: The brand named by the user (for ``brand_only``).
        models: Example models of that brand (for ``brand_only``).
        shown: How many cars were shown (for ``out_of_range``).

    Returns:
        The question text.
    """
    if kind == "brand_only":
        examples = ", ".join((models or [])[:4])
        return _pick(
            language,
            f"Which {brand} model do you mean? For example: {examples}.",
            f"تقصد أنهي موديل من {brand}؟ مثلًا: {examples}.",
        )
    if kind == "no_results":
        return _pick(
            language,
            "I haven't shown you any cars yet. Tell me what you are looking for, or name a model.",
            "لسه مورتكش عربيات. قولي بتدور على إيه، أو اسم موديل معين.",
        )
    if kind == "out_of_range":
        return _pick(
            language,
            f"I only showed you {shown} cars. Which one do you mean?",
            f"أنا وريتك {shown} عربيات بس. تقصد أنهي واحدة؟",
        )
    return _pick(
        language,
        "I'm not sure which car you mean. Tell me the model (for example Tucson), or say "
        '"the first one" for a car I showed you.',
        'مش متأكد تقصد أنهي عربية. قولي اسم الموديل (مثلًا توسان)، أو قول "الأولى" '
        "لعربية من اللي وريتهالك.",
    )
