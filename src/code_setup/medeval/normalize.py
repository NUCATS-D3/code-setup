"""Canonical forms for medication names, doses, and frequencies.

Scoring compares normalized values, so "500mg twice a day" and "500 mg BID"
count as the same answer.
"""

import re

_UNITS = {
    "mg": "mg",
    "mcg": "mcg",
    "µg": "mcg",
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

_AMOUNT = r"(?:\d[\d,]*(?:\.\d+)?|\.\d+)"
# Ranges ("1-2 puffs") and concentrations ("5 mg/mL") are kept whole; "to" is not
# a range separator, so "increased from 50 to 100 mg" still finds "100 mg".
DOSE_PATTERN = re.compile(
    rf"(?P<amount>{_AMOUNT})(?:\s*[-–]\s*(?P<upper>{_AMOUNT}))?"
    r"\s*(?P<unit>mcg|µg|ug|mg|ml|iu|units?|u|puffs?|grams?|g)"
    r"(?:\s*/\s*(?P<per>ml))?\b",
    re.IGNORECASE,
)

# Ordered: longer or more specific phrases first.
_SCHEDULES = [
    (r"\bq\s*(\d+)\s*h\b|\bevery\s+(\d+)\s+hours?\b", None),
    (r"\bfour times (?:a|per) day\b|\bfour times daily\b|\bq\.?i\.?d\.?\b", "qid"),
    (r"\bthree times (?:a|per) day\b|\bthree times daily\b|\bt\.?i\.?d\.?\b", "tid"),
    (r"\btwice (?:a|per) day\b|\btwice daily\b|\bb\.?i\.?d\.?\b", "bid"),
    (r"\bonce (?:a|per) week\b|\bonce weekly\b|\bevery week\b|\bweekly\b", "weekly"),
    (r"\bat bedtime\b|\bnightly\b|\bat night\b|\bq\.?h\.?s\.?\b", "qhs"),
    (r"\bevery morning\b|\bin the morning\b|\bq\.?a\.?m\.?\b", "qam"),
    (
        r"\bonce (?:a|per) day\b|\bonce daily\b|\bevery day\b|\bdaily\b|\bq\.?d\.?\b",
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
    return _clean(re.sub(r"[^\w\s-]", " ", name)) or None


def normalize_dose(dose: str | None) -> str | None:
    if dose is None:
        return None
    match = DOSE_PATTERN.search(dose)
    if not match:
        return _clean(dose) or None
    amount = _amount(match["amount"])
    if match["upper"]:
        amount += f"-{_amount(match['upper'])}"
    unit = _UNITS[match["unit"].lower()]
    if match["per"]:
        unit += f"/{_UNITS[match['per'].lower()]}"
    return f"{amount} {unit}"


def _amount(text: str) -> str:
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
            if code is None:
                hours = match.group(1) or match.group(2)
                code = f"q{hours}h"
            schedule = code
            break
    prn = "prn" if _PRN.search(text) else None
    parts = [p for p in (schedule, prn) if p]
    return " ".join(parts) or None


def normalize_frequency(frequency: str | None) -> str | None:
    if frequency is None:
        return None
    return find_frequency(frequency) or _clean(frequency) or None
