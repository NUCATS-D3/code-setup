"""Canonical forms for medication names, doses, and frequencies.

Scoring compares normalized values, so "500mg twice a day" and "500 mg BID"
count as the same answer.
"""

import re

_UNITS = {
    "mg": "mg",
    "mcg": "mcg",
    "µg": "mcg",  # micro sign
    "μg": "mcg",  # Greek mu, which looks the same
    "ug": "mcg",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "ml": "mL",
    "unit": "units",
    "units": "units",
    "u": "units",
    "iu": "units",
    "puff": "puffs",
    "puffs": "puffs",
}

# A comma only groups thousands ("1,000"); "1,5" or "1e3" is not read as an amount.
# Match the whole fraction before a search can pick up just its denominator.
_FRACTION = r"(?:\d+\s+)?\d+\s*[/⁄]\s*\d+"
_DECIMAL = r"(?:\d{1,3}(?:,\d{3})+(?![\d,])|\d+)(?:\.\d+)?|\.\d+"
_AMOUNT = rf"(?<![\w.])(?<!\d,)(?:{_FRACTION}|{_DECIMAL})"
_UNIT = r"(?:mcg|µg|μg|ug|mg|ml|iu|units?|u|puffs?|grams?|g)"
# Ranges ("1-2 puffs") and concentrations ("5 mg/mL") are kept whole; "to" is not
# a range separator, so "increased from 50 to 100 mg" still finds "100 mg".
DOSE_PATTERN = re.compile(
    rf"(?P<amount>{_AMOUNT})(?:\s*[-–]\s*(?P<upper>{_AMOUNT}))?"
    rf"\s*(?P<unit>{_UNIT})"
    r"(?:\s*(?:/|\bper\s)\s*(?P<per>ml))?\b",
    re.IGNORECASE,
)
# "50 mg-100 mg" is the range "50-100 mg" when both units are the same.
_REPEATED_UNIT = re.compile(
    rf"(?P<amount>{_AMOUNT})\s*(?P<unit>{_UNIT})\s*(?P<dash>[-–])\s*"
    rf"(?=(?:{_AMOUNT})\s*(?P<next>{_UNIT})\b)",
    re.IGNORECASE,
)
# How a dose is given ("PO", "IV", "per tube") is not part of the dose.
# Bare "OS" (left eye) and "sq" ("per sq m", body surface area) are not routes here.
_ROUTE = re.compile(
    r"\s*\b(?:(?:per|by|via)\s+(?:os|mouth|(?:\w{1,7}[-\s]?)?tube)"
    r"|(?:ng|g|j|peg|feeding)[-\s]?tube"
    r"|p\.?o\.?|i\.?v\.?|i\.?m\.?|s\.?c\.?|subq|rectally|p\.?r\.?)(?![\w.])",
    re.IGNORECASE,
)
# A denominator ("/kg", "per day", "/5 mL") or a second amount ("+ 125 mg") is part
# of the dose, so it is kept, in a normalized spelling.
_MORE_DOSE = re.compile(
    rf"\s*(?:/|\bper\b|(?:[-–+&]|\band\b)\s*{_AMOUNT}\s*{_UNIT}\b)", re.IGNORECASE
)

_HOURS = r"(?:h|hrs?|hours?)"
_TIMES = {
    1: r"(?:(?:one|1)[\s-]+times?|1\s*x|x\s*1)",
    2: r"(?:twice|two[\s-]+times|2[\s-]+times|2x|x\s*2)",
    3: r"(?:three[\s-]+times|3[\s-]+times|3x|x\s*3)",
    4: r"(?:four[\s-]+times|4[\s-]+times|4x|x\s*4)",
}


def _times(n: int, period: str, adverb: str) -> str:
    """Match "twice a day", "2 times per day", "2x daily" and the like."""
    return rf"\b{_TIMES[n]}[\s-]*(?:(?:a|per)[\s-]+{period}|{adverb})\b"


# Keep other counts intact before the generic daily and weekly rules can match.
_COUNTED = r"\b(?:\w+[\s-]+times|\d+\s*x|x\s*\d+)[\s-]*(?:daily|weekly)\b"

# Ordered: longer or more specific phrases first. None derives the code from the match.
_SCHEDULES = [
    (rf"\bq\s*(\d+)\s*[-–]\s*(\d+)\s*{_HOURS}\b|\bevery\s+(\d+)\s*(?:[-–]|to)\s*(\d+)\s*{_HOURS}\b", None),
    (rf"\bq\s*(\d+)\s*{_HOURS}\b|\bevery\s+(\d+)\s*{_HOURS}\b", None),
    (rf"{_times(4, 'day', 'daily')}|\bq\.?i\.?d\.?\b", "qid"),
    (rf"{_times(3, 'day', 'daily')}|\bt\.?i\.?d\.?\b", "tid"),
    (
        (
            rf"{_times(2, 'day', 'daily')}|\bb\.?i\.?d\.?\b"
            r"|\b(?:every\s+|in the\s+)?morning and (?:at\s+|in the\s+|every\s+)?"
            r"(?:night|evening|bedtime)\b"
            r"|\b(?:every\s+|in the\s+)?(?:evening|night) and (?:in the\s+|every\s+)?morning\b"
        ),
        "bid",
    ),
    (_times(3, "week", "weekly"), "3x weekly"),
    (_times(2, "week", "weekly"), "2x weekly"),
    (_times(1, "day", "daily"), "daily"),
    (_times(1, "week", "weekly"), "weekly"),
    (rf"(?P<counted>{_COUNTED})", None),
    (r"\bonce (?:a|per) week\b|\bonce weekly\b|\bevery week\b|\bweekly\b|\bqweek\b", "weekly"),
    (r"\bq\.?o\.?d\.?(?!\w)|\bevery other day\b", "qod"),
    (
        (
            r"\bat bedtime\b|\bnightly\b|\bat night\b|\bevery night\b"
            r"|\bq\.?h\.?s\.?(?!\w)|\bh\.?s\.?(?![\w-])"
        ),
        "qhs",
    ),
    (r"\bevery evening\b|\bin the evening\b|\bq\.?p\.?m\.?(?!\w)", "qpm"),
    (r"\bevery morning\b|\bin the morning\b|\bq\.?a\.?m\.?\b", "qam"),
    (
        r"\bonce (?:a|per) day\b|\bonce daily\b|\bevery day\b|\bdaily\b|\bq\.?d\.?\b|\bqday\b",
        "daily",
    ),
]
_SCHEDULES = [(re.compile(p, re.IGNORECASE), code) for p, code in _SCHEDULES]
_PRN = re.compile(r"\bas needed\b|\bp\.?r\.?n\.?\b", re.IGNORECASE)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def normalize_name(name: str | None) -> str | None:
    if name is None:
        return None
    # Lowercase first: some letters ("İ") lowercase to a letter plus a combining mark,
    # which the punctuation filter then has to remove in the same pass.
    return _clean(re.sub(r"[^\w\s-]", " ", name.lower())) or None


def normalize_dose(dose: str | None) -> str | None:
    if dose is None:
        return None
    dose = _ROUTE.sub("", dose)
    dose = _REPEATED_UNIT.sub(_join_range, dose)
    for match in DOSE_PATTERN.finditer(dose):
        # IGNORECASE also matches look-alike letters such as "ı" and "ſ" that .lower()
        # keeps; skip such a unit instead of failing the whole run.
        result = _format(match)
        if result is None:
            continue
        if _MORE_DOSE.match(dose, match.end()):
            result += _rest(dose[match.end() :])
        return result
    return _clean(dose) or None


def _format(match: re.Match) -> str | None:
    unit = _UNITS.get(match["unit"].lower())
    per = _UNITS.get(match["per"].lower()) if match["per"] else None
    if unit is None or (match["per"] and per is None):
        return None
    amount = _amount(match["amount"])
    if match["upper"]:
        amount += f"-{_amount(match['upper'])}"
    return f"{amount} {unit}/{per}" if per else f"{amount} {unit}"


def _join_range(match: re.Match) -> str:
    unit = _UNITS.get(match["unit"].lower())
    if unit is not None and unit == _UNITS.get(match["next"].lower()):
        return match["amount"] + match["dash"]
    return match[0]


def _rest(text: str) -> str:
    """Normalize what follows a dose: "/ 5mL" -> "/5 mL", " per day" -> "/day"."""
    text = re.sub(r"\s*(?:/|\bper\b)\s*", "/", text.lower().replace("–", "-"))
    text = re.sub(r"/(?:hours?|hrs?|h)\b", "/hr", text)
    text = re.sub(r"/(?:days?|d)\b", "/day", text)
    text = re.sub(r"\s*(?:[+&]|\band\b)\s*", " + ", text)
    text = re.sub(r"\s*-\s*", " - ", text)
    text = DOSE_PATTERN.sub(lambda m: _format(m) or m[0], text)
    return re.sub(r"\s+", " ", text).rstrip()


def _amount(text: str) -> str:
    if "/" in text or "⁄" in text:
        return re.sub(r"\s*[/⁄]\s*", "/", _clean(text))
    amount = text.replace(",", "")
    if amount.startswith("."):
        amount = "0" + amount
    if "." in amount:
        amount = amount.rstrip("0").rstrip(".")
    return amount


def find_frequency(text: str) -> str | None:
    """Return the canonical frequency mentioned in ``text``, or None."""
    schedule = None
    for pattern, code in _SCHEDULES:
        match = pattern.search(text)
        if match:
            if match.lastgroup == "counted":
                code = _clean(match["counted"].replace("-", " "))
            elif code is None:
                hours = "-".join(g for g in match.groups() if g)
                code = f"q{hours}h"
            schedule = code
            break
    prn = "prn" if _PRN.search(text) else None
    parts = [p for p in (schedule, prn) if p]
    return " ".join(parts) or None


def normalize_frequency(frequency: str | None) -> str | None:
    if frequency is None:
        return None
    # A taper or step change ("BID x 7 days then daily", "daily then as needed") is not
    # one schedule; keep it as written. "Daily for 5 days, then stop" has one schedule,
    # and "bid then bid" changes only the dose, so both normalize as usual.
    steps = [find_frequency(step) for step in re.split(r"\bthen\b", frequency, flags=re.IGNORECASE)]
    steps = [code for code in steps if code]
    if len(set(steps)) >= 2 and any(code != "prn" for code in steps):
        return _clean(frequency)
    # "Up to 4 times a day" is a cap, not a schedule. Read the schedule from the rest
    # ("every 4-6 hours as needed, up to 4 times a day" is q4-6h prn); with no
    # schedule besides the cap, keep the text as written.
    rest = re.sub(r"\bup to\b[^,;]*", " ", frequency, flags=re.IGNORECASE)
    if rest != frequency:
        found = find_frequency(rest)
        return found if found and found != "prn" else _clean(frequency)
    found = find_frequency(frequency)
    # "prn" alone would drop a schedule we don't recognize, such as "3 per day".
    if found == "prn" and re.search(r"\d", _PRN.sub("", frequency)):
        return _clean(frequency)
    return found or _clean(frequency) or None
