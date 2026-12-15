import pytest

from code_setup.medeval.normalize import (
    find_frequency,
    normalize_dose,
    normalize_frequency,
    normalize_name,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("500mg", "500 mg"),
        ("500 MG", "500 mg"),
        ("0.50 mg", "0.5 mg"),
        ("1,000 mg", "1000 mg"),
        ("50,000 units", "50000 units"),
        ("20 U", "20 units"),
        ("75 µg", "75 mcg"),
        ("2 puffs", "2 puffs"),
        ("1 g", "1 g"),
        # Normalizing must not drop information that changes the dose.
        (".5 mg", "0.5 mg"),
        ("1-2 puffs", "1-2 puffs"),
        ("0.5 – 1.0 mg", "0.5-1 mg"),
        ("5 mg/mL", "5 mg/mL"),
        ("10 IU", "10 units"),
        ("2 grams", "2 g"),
        ("1 ıu, then 5 mg", "5 mg"),  # an unknown look-alike unit doesn't hide a later dose
        ("one tablet", "one tablet"),
        (None, None),
    ],
)
def test_normalize_dose(raw, expected):
    assert normalize_dose(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("twice daily", "bid"),
        ("BID", "bid"),
        ("b.i.d.", "bid"),
        ("twice a day", "bid"),
        ("once a day", "daily"),
        ("QD", "daily"),
        ("three times a day", "tid"),
        ("at bedtime", "qhs"),
        ("nightly", "qhs"),
        ("every morning", "qam"),
        ("once weekly", "weekly"),
        ("every 6 hours as needed", "q6h prn"),
        ("q8h PRN", "q8h prn"),
        ("once daily as needed", "daily prn"),
        ("as needed", "prn"),
        ("as needed for pain", "prn"),
        # Different schedules must stay different.
        ("twice weekly", "2x weekly"),
        ("two times a week", "2x weekly"),
        ("three times weekly", "3x weekly"),
        ("2 times a day", "bid"),
        ("3x daily", "tid"),
        ("q6 hours", "q6h"),
        ("every 8 hrs", "q8h"),
        ("q4-6h prn", "q4-6h prn"),
        ("every 4 to 6 hours as needed", "q4-6h prn"),
        # An unrecognized schedule is kept as written, not reduced to "prn".
        ("as needed up to 3 per day", "as needed up to 3 per day"),
        ("with meals", "with meals"),
        (None, None),
    ],
)
def test_normalize_frequency(raw, expected):
    assert normalize_frequency(raw) == expected


def test_find_frequency_returns_none_without_a_schedule():
    assert find_frequency("for blood pressure.") is None


def test_normalize_name_ignores_case_and_punctuation():
    assert normalize_name("  Insulin  Glargine. ") == "insulin glargine"
