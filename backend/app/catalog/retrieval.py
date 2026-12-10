"""Retrieval: find the dataset rows for the car(s) the user means.

This is the "R" in RAG. Everything the chatbot may say about a car must come
from the rows returned here. No LLM calls: plain Python, instant, testable.

Public functions:
    get_rows(car_ids): full rows (clean dicts) for these car ids.
    resolve_cars(message, last_results): which car(s) does the message mean?
    field_values(rows, field): distinct non-empty values of one field.

Known limits:
    * Arabic model names come from a hand-written table (MODEL_AR). A
      spelling that is not in the table and not close to one falls through
      to "not_found".
    * A few model names are also normal English words (Seal, Swift, Superb,
      Venue...).
    * Only ordinals 1-3 are understood ("first", "second", "third").
"""

import difflib
import re

import pandas as pd

from app.catalog import dataset

# --------------------------------------------------------------------------
# 1. Rows
# --------------------------------------------------------------------------

_BY_ID = dataset.CARS.set_index("car_id", drop=False)
_INT_FIELDS = {
    "car_id",
    "year",
    "price_egp",
    "seats",
    "horsepower",
    "trunk_capacity_l",
    "airbags",
    "engine_cc",
    "mileage_km",
}


def _clean_value(column, value):
    """Converts one pandas value to a plain Python value (or None)."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    if column == "is_ev":
        return bool(value)
    if column in _INT_FIELDS:
        return int(value)
    if hasattr(value, "item"):  # numpy scalar -> plain Python
        return value.item()
    return value


def _row_to_dict(row):
    """Converts one dataset row to a clean dict.

    EVs report kWh per 100 km, every other car liters per 100 km, so the dict
    also gets a ``fuel_consumption_unit`` key.
    """
    clean = {col: _clean_value(col, row[col]) for col in dataset.CARS.columns}
    # EVs report kWh per 100 km, every other car liters per 100 km
    clean["fuel_consumption_unit"] = (
        "kWh/100km" if clean["is_ev"] else "L/100km"
    )
    return clean


def get_rows(car_ids):
    """Returns the full dataset rows for some car ids.

    Args:
        car_ids: Dataset ids of the wanted cars.

    Returns:
        One dict per car, in the same order as ``car_ids``. Unknown ids are
        skipped.
    """
    return [_row_to_dict(_BY_ID.loc[i]) for i in car_ids if i in _BY_ID.index]


def field_values(rows, field):
    """Returns the distinct non-empty values of one field.

    Args:
        rows: Car dicts, as returned by ``get_rows``.
        field: The field name, for example ``"price_egp"``.

    Returns:
        The sorted values. A single value means the field is constant across
        the rows.
    """
    values = {r[field] for r in rows if r.get(field) is not None}
    return sorted(values)


# --------------------------------------------------------------------------
# 2. Text normalisation (English + Arabic)
# --------------------------------------------------------------------------

AR_MARKS = re.compile(r"[\u064B-\u065F\u0670\u0640]")  # tashkeel + tatweel
AR_MAP = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}
)
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_AR_PREFIX = re.compile(r"^[وبفكل]?ال(?=\w{3,})")  # (و/ب/ف/ك/ل +) ال


def normalize_tokens(text):
    """Splits text into lowercase tokens with Arabic spelling variants unified.

    Removes diacritics, unifies letter forms (أ/إ/آ -> ا, ة -> ه, ...), converts
    Arabic digits to ASCII and strips the Arabic article "ال".

    Args:
        text: Any English or Arabic text.

    Returns:
        The list of normalized tokens.
    """
    t = AR_MARKS.sub("", text.lower()).translate(AR_MAP).translate(AR_DIGITS)
    t = re.sub(r"[^\w\s]|_", " ", t)
    return [_AR_PREFIX.sub("", tok) for tok in t.split()]


# --------------------------------------------------------------------------
# 3. Name tables
# --------------------------------------------------------------------------

EXTRA_BRANDS_EN = {
    "mercedes": "Mercedes-Benz",
    "benz": "Mercedes-Benz",
    "merc": "Mercedes-Benz",
    "vw": "Volkswagen",
    "chevy": "Chevrolet",
    "mitsu": "Mitsubishi",
    "tiggo": "Chery",
}  # "Tiggo" alone = 3 models, so ask which one

EXTRA_MODELS_EN = {
    "rav 4": "RAV4",
    "santafe": "Santa Fe",
    "xtrail": "X-Trail",
    "ioniq5": "Ioniq 5",
    "grand i 10": "Grand i10",
    "i10": "Grand i10",
    "mg 4": "MG4",
    "mg 5": "MG5",
    "mg 6": "MG6",
    "sandero": "Sandero Stepway",
    "stepway": "Sandero Stepway",
    "omoda": "Omoda 5",
    "arrizo": "Arrizo 5",
    "atto": "Atto 3",
    "x70": "X70 Plus",
    "x90": "X90 Plus",
    "cs35": "CS35 Plus",
    "cs75": "CS75 Plus",
    "glc": "GLC 200",
    "gla": "GLA 200",
    "cla": "CLA 200",
    "c 180": "C180",
    "c 200": "C200",
    "e 200": "E200",
    "320 i": "320i",
    "520 i": "520i",
    "x 1": "X1",
    "x 3": "X3",
}

BRAND_AR = {
    "تويوتا": "Toyota",
    "هيونداي": "Hyundai",
    "هيوندا": "Hyundai",
    "كيا": "Kia",
    "نيسان": "Nissan",
    "شيفروليه": "Chevrolet",
    "شيفرولت": "Chevrolet",
    "ميتسوبيشي": "Mitsubishi",
    "ميتسوبيشى": "Mitsubishi",
    "سوزوكي": "Suzuki",
    "مرسيدس": "Mercedes-Benz",
    "بي ام دبليو": "BMW",
    "بي ام": "BMW",
    "اودي": "Audi",
    "فولكس فاجن": "Volkswagen",
    "فولكس": "Volkswagen",
    "فورد": "Ford",
    "بيجو": "Peugeot",
    "رينو": "Renault",
    "رينولت": "Renault",
    "سكودا": "Skoda",
    "فيات": "Fiat",
    "شيري": "Chery",
    "جيلي": "Geely",
    "هافال": "Haval",
    "ام جي": "MG",
    "بي واي دي": "BYD",
    "شانجان": "Changan",
    "جيتور": "Jetour",
    "جايكو": "Jaecoo",
    "لادا": "Lada",
    "دي اف اس كيه": "DFSK",
}

MODEL_AR = {
    # Toyota
    "كورولا كروس": "Corolla Cross",
    "كورولا": "Corolla",
    "كامري": "Camry",
    "يارس": "Yaris",
    "ياريس": "Yaris",
    "فورتشنر": "Fortuner",
    "هايلوكس": "Hilux",
    "هايلكس": "Hilux",
    "راف فور": "RAV4",
    "رايز": "Raize",
    # Hyundai
    "اكسنت": "Accent",
    "كريتا": "Creta",
    "النترا": "Elantra",
    "جراند اي 10": "Grand i10",
    "ايونيك 5": "Ioniq 5",
    "سانتافي": "Santa Fe",
    "سانتا في": "Santa Fe",
    "توسان": "Tucson",
    "فينيو": "Venue",
    # Kia
    "سيراتو": "Cerato",
    "بيكانتو": "Picanto",
    "سلتوس": "Seltos",
    "سولوتو": "Soluto",
    "سونيت": "Sonet",
    "سبورتاج": "Sportage",
    # Nissan
    "جوك": "Juke",
    "كيكس": "Kicks",
    "قاشقاي": "Qashqai",
    "قشقاي": "Qashqai",
    "سنترا": "Sentra",
    "صني": "Sunny",
    "اكس تريل": "X-Trail",
    # Renault
    "كابتشر": "Captur",
    "داستر": "Duster",
    "كارديان": "Kardian",
    "لوجان": "Logan",
    "ساندرو ستيبواي": "Sandero Stepway",
    "ساندرو": "Sandero Stepway",
    # Skoda
    "فابيا": "Fabia",
    "كاميك": "Kamiq",
    "كاروك": "Karoq",
    "كودياك": "Kodiaq",
    "اوكتافيا": "Octavia",
    "سوبيرب": "Superb",
    # Suzuki
    "ديزاير": "Dzire",
    "ارتيجا": "Ertiga",
    "فرونكس": "Fronx",
    "سويفت": "Swift",
    # MG
    "اتش اس": "HS",
    "ام جي 4": "MG4",
    "ام جي 5": "MG5",
    "ام جي 6": "MG6",
    "زد اس": "ZS",
    # Chery
    "اريزو 5": "Arrizo 5",
    "اومودا 5": "Omoda 5",
    "تيجو 4 برو": "Tiggo 4 Pro",
    "تيجو 7 برو": "Tiggo 7 Pro",
    "تيجو 8 برو": "Tiggo 8 Pro",
    # Mitsubishi
    "اتراج": "Attrage",
    "اكسباندر": "Xpander",
    "اوتلاندر": "Outlander",
    "اكليبس كروس": "Eclipse Cross",
    # Geely / BYD / Haval / Chevrolet / Ford
    "كولراي": "Coolray",
    "امجراند": "Emgrand",
    "مونجارو": "Monjaro",
    "ستاراي": "Starray",
    "اتو 3": "Atto 3",
    "دولفين": "Dolphin",
    "سيجل": "Seagull",
    "سيل": "Seal",
    "جوليون": "Jolion",
    "دارجو": "Dargo",
    "كابتيفا": "Captiva",
    "جروف": "Groove",
    "اوبترا": "Optra",
    "تيريتوري": "Territory",
}

# model name -> brand, from the dataset
_BRAND_OF_MODEL = (
    dataset.CARS.drop_duplicates("model").set_index("model")["brand"].to_dict()
)
_BRANDS = set(dataset.CARS.brand.unique())


def _join(tokens):
    return " ".join(tokens)


def _build_aliases():
    """Builds the lookup tables of brand and model aliases.

    Returns:
        A pair of dicts mapping an alias (a tuple of tokens) to the canonical
        brand name and to the canonical model name.
    """
    brands, models = {}, {}
    for b in _BRANDS:
        brands[tuple(normalize_tokens(b))] = b
    for alias, b in EXTRA_BRANDS_EN.items():
        brands[tuple(normalize_tokens(alias))] = b
    for alias, b in BRAND_AR.items():
        brands[tuple(normalize_tokens(alias))] = b
    for m in _BRAND_OF_MODEL:
        models[tuple(normalize_tokens(m))] = m
    for alias, m in {**EXTRA_MODELS_EN, **MODEL_AR}.items():
        if m in _BRAND_OF_MODEL:
            models[tuple(normalize_tokens(alias))] = m
    # a 2+ word prefix of a model name ("tiggo 7", "song plus") when it
    # points to ONE model
    prefix_owners = {}
    for m in _BRAND_OF_MODEL:
        tokens = tuple(normalize_tokens(m))
        for n in range(2, len(tokens)):
            prefix_owners.setdefault(tokens[:n], set()).add(m)
    for prefix, owners in prefix_owners.items():
        if len(owners) == 1 and prefix not in models:
            models[prefix] = next(iter(owners))
    return brands, models


_BRAND_ALIASES, MODEL_ALIASES = _build_aliases()


# --------------------------------------------------------------------------
# 4. Finding names in a message
# --------------------------------------------------------------------------


def _find(tokens, alias, used):
    """Returns the start indexes of an alias in tokens, skipping used spots."""
    n = len(alias)
    hits = []
    for i in range(len(tokens) - n + 1):
        if tuple(tokens[i : i + n]) == alias and not any(
            j in used for j in range(i, i + n)
        ):
            hits.append(i)
    return hits


def find_models_and_brands(tokens):
    """Finds the car models and brands named in a list of tokens.

    Models are searched first, longest alias first, so "corolla cross" beats
    "corolla". Brands are searched on the tokens no model used.

    Args:
        tokens: Output of ``normalize_tokens``.

    Returns:
        A tuple ``(models, brands, used_positions)``. Models and brands are in
        reading order.
    """
    used = set()
    brand_hits, model_hits = [], []  # (position, name)

    # brands first, only to validate digit-only models like "2008" or "580"
    brands_seen = set()
    for alias, brand in _BRAND_ALIASES.items():
        if _find(tokens, alias, set()):
            brands_seen.add(brand)

    # models: longest alias first, so "corolla cross" beats "corolla"
    for alias in sorted(MODEL_ALIASES, key=lambda a: (-len(a), -len(_join(a)))):
        model = MODEL_ALIASES[alias]
        if (
            all(tok.isdigit() for tok in alias)
            and _BRAND_OF_MODEL[model] not in brands_seen
        ):
            continue  # a bare number is probably a year
        for pos in _find(tokens, alias, used):
            model_hits.append((pos, model))
            used.update(range(pos, pos + len(alias)))

    # brands on the tokens no model used
    for alias in sorted(
        _BRAND_ALIASES, key=lambda a: (-len(a), -len(_join(a)))
    ):
        for pos in _find(tokens, alias, used):
            brand_hits.append((pos, _BRAND_ALIASES[alias]))
            used.update(range(pos, pos + len(alias)))

    return (
        [m for _, m in sorted(model_hits)],
        [b for _, b in sorted(brand_hits)],
        used,
    )


_FUZZY_CANDIDATES = {
    _join(alias): ("model", model)
    for alias, model in MODEL_ALIASES.items()
    if len(alias) == 1 and len(alias[0]) >= 5 and not alias[0].isdigit()
}
_FUZZY_CANDIDATES.update(
    {
        _join(alias): ("brand", brand)
        for alias, brand in _BRAND_ALIASES.items()
        if len(alias) == 1 and len(alias[0]) >= 5
    }
)


def _fuzzy(tokens):
    """Finds models and brands despite a typo such as "tucsun".

    Only used when nothing matched exactly.
    """
    models, brands = [], []
    for tok in tokens:
        if len(tok) < 5 or tok.isdigit():
            continue
        close = difflib.get_close_matches(
            tok, _FUZZY_CANDIDATES, n=1, cutoff=0.8
        )
        # a typo keeps the first letter and about the same length
        # ("grand" is NOT "emgrand")
        if (
            close
            and close[0][0] == tok[0]
            and abs(len(close[0]) - len(tok)) <= 2
        ):
            kind, name = _FUZZY_CANDIDATES[close[0]]
            (models if kind == "model" else brands).append(name)
    return models, brands


# --------------------------------------------------------------------------
# 5. Ordinals ("the second one")
# --------------------------------------------------------------------------

_ORDINAL_WORDS = {
    0: {"first", "1st", "اولي", "اول", "اوله"},
    1: {"second", "2nd", "تانيه", "ثانيه", "تاني", "ثاني"},
    2: {"third", "3rd", "تالته", "ثالثه", "تالت", "ثالث"},
}


def find_ordinals(tokens):
    """Finds ordinal words such as "the second one".

    Args:
        tokens: Output of ``normalize_tokens``.

    Returns:
        Zero-based indexes (0, 1 or 2) in reading order, without duplicates.
    """
    found = []
    for i, tok in enumerate(tokens):
        for index, words in _ORDINAL_WORDS.items():
            if tok in words and index not in found:
                found.append(index)
        if (
            tok in ("option", "number", "result")
            and i + 1 < len(tokens)
            and tokens[i + 1] in ("1", "2", "3")
        ):
            index = int(tokens[i + 1]) - 1
            if index not in found:
                found.append(index)
    return found


# --------------------------------------------------------------------------
# 6. Main entry point
# --------------------------------------------------------------------------


def _model_group(model, tokens, used):
    """Builds the result group (label and rows) of one named model."""
    brand = _BRAND_OF_MODEL[model]
    rows = dataset.CARS[
        (dataset.CARS.model == model) & (dataset.CARS.brand == brand)
    ]
    # a trim word ("Premium") narrows the rows, only if it is not part of
    # a name already used
    free = [t for i, t in enumerate(tokens) if i not in used]
    mask = [
        bool(normalize_tokens(t)) and _trim_in(free, normalize_tokens(t))
        for t in rows.trim
    ]
    narrowed = rows[mask]
    if 0 < len(narrowed) < len(rows):
        rows = narrowed
    return {"label": f"{brand} {model}", "rows": get_rows(rows.car_id.tolist())}


def _trim_in(tokens, trim_tokens):
    """Checks whether the trim tokens appear in the message tokens."""
    n = len(trim_tokens)
    return any(
        tokens[i : i + n] == trim_tokens for i in range(len(tokens) - n + 1)
    )


def resolve_cars(message, last_results=None):
    """Works out which car(s) a message means.

    Args:
        message: What the user typed.
        last_results: Car ids shown earlier, so "the second one" can be
            resolved.

    Returns:
        A dict ``{"status": ..., "groups": [...], "brands": [...]}``. Status is:

        * ``"ok"``: ``groups`` is ``[{"label": "Hyundai Tucson", ...}]``
        * ``"brand_only"``: a brand but no model, so ask which model
        * ``"no_results"``: "the first one" but nothing was shown yet
        * ``"out_of_range"``: "the third one" but fewer cars were shown
        * ``"not_found"``: no car recognised
    """
    last_results = last_results or []
    tokens = normalize_tokens(message)

    # "the second one" refers to the cars shown earlier
    ordinals = find_ordinals(tokens)
    if ordinals:
        if not last_results:
            models, brands, _ = find_models_and_brands(tokens)
            if not models:
                return {"status": "no_results", "groups": [], "brands": []}
        else:
            if any(i >= len(last_results) for i in ordinals):
                return {"status": "out_of_range", "groups": [], "brands": []}
            groups = []
            for i in ordinals:
                row = get_rows([last_results[i]])
                if row:
                    # The exact version: two cars of one model may be in the
                    # list, so the label includes trim, year and condition.
                    car = row[0]
                    label = (
                        f"{car['brand']} {car['model']} {car['trim']} "
                        f"({car['year']}, {car['condition']})"
                    )
                    groups.append({"label": label, "rows": row})
            return {"status": "ok", "groups": groups, "brands": []}

    models, brands, used = find_models_and_brands(tokens)
    if not models and not brands:
        models, brands = _fuzzy(tokens)
        used = set()

    if models:
        seen, groups = set(), []
        for model in models:
            if model not in seen:
                seen.add(model)
                groups.append(_model_group(model, tokens, used))
        return {"status": "ok", "groups": groups, "brands": []}
    if brands:
        return {
            "status": "brand_only",
            "groups": [],
            "brands": list(dict.fromkeys(brands)),
        }
    return {"status": "not_found", "groups": [], "brands": []}
