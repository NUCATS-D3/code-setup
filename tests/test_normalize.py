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


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # A hyphen between the count and "daily" must not fall through to "daily".
        ("twice-daily", "bid"),
        ("Twice-Daily", "bid"),
        ("three-times-daily", "tid"),
        ("three times-daily", "tid"),
        ("four-times-daily", "qid"),
        ("2x-daily", "bid"),
        ("twice-weekly", "2x weekly"),
    ],
)
def test_hyphenated_frequency_matches_spaced_form(raw, expected):
    assert normalize_frequency(raw) == expected
    assert normalize_frequency(raw) == normalize_frequency(raw.replace("-", " "))


@pytest.mark.parametrize("raw", ["x2 daily", "X2 daily", "x 2 daily"])
def test_x2_daily_is_not_merged_with_daily(raw):
    # "x2" is twice; either recognize it or keep the text, never "daily".
    assert normalize_frequency(raw) != "daily"
    assert normalize_frequency(raw) in ("bid", " ".join(raw.lower().split()))


@pytest.mark.parametrize(
    ("dose", "other"),
    [
        # A per-weight, per-time or per-volume denominator changes the dose.
        ("1 mg/kg", "1 mg"),
        ("1mg/kg", "1 mg"),
        ("1 mg / kg", "1 mg"),
        ("50 mcg/hr", "50 mcg"),
        ("50 mcg/h", "50 mcg"),
        ("10 units/kg", "10 units"),
        ("2 mg/kg/day", "2 mg/kg"),
        ("2.5 mg/5 mL", "2.5 mg"),
        ("2.5 mg/5 mL", "2.5 mg/mL"),
        ("10mg/0.5ml", "10 mg"),
        ("10mg/0.5ml", "10 mg/mL"),
        # A combination product is not its first component.
        ("25mg/12.5mg", "25 mg"),
    ],
)
def test_dose_denominator_is_not_dropped(dose, other):
    assert normalize_dose(dose) != normalize_dose(other)


@pytest.mark.parametrize(
    ("dose", "same"),
    [
        ("50 mg-100 mg", "50-100 mg"),
        ("50mg - 100mg", "50-100 mg"),
        ("5 mg per mL", "5 mg/mL"),
        ("5 mg per ml", "5 mg/mL"),
        # Existing concentration behaviour.
        ("5mg/ml", "5 mg/mL"),
        ("5 MG / ML", "5 mg/mL"),
    ],
)
def test_equivalent_dose_spellings_agree(dose, same):
    assert normalize_dose(dose) == normalize_dose(same)


def test_decimal_comma_is_not_read_as_thousands():
    # "1,5 mg" is 1.5 mg in many locales; keeping the text is fine, 15 mg is not.
    assert normalize_dose("1,5 mg") != "15 mg"
    assert normalize_dose("1,5 mg") != normalize_dose("15 mg")
    assert normalize_dose("1,5 mg") in ("1.5 mg", "1,5 mg")


def test_thousands_comma_still_groups():
    assert normalize_dose("1,000 mg") == normalize_dose("1000 mg")
    assert normalize_dose("12,500 units") == normalize_dose("12500 units")


@pytest.mark.parametrize("dose", ["1,00 mg", "1,0000 mg", "10,00,000 units"])
def test_malformed_thousands_groups_are_not_merged(dose):
    # Only groups of exactly three digits are thousands separators.
    assert normalize_dose(dose) != normalize_dose(dose.replace(",", ""))


def test_e_notation_is_not_cut_to_its_exponent():
    assert normalize_dose("1e3 mg") != "3 mg"
    assert normalize_dose("1e3 mg") != normalize_dose("3 mg")
    assert normalize_dose("1e3 mg") in ("1000 mg", "1e3 mg")


@pytest.mark.parametrize(
    ("dose", "same"),
    [
        ("1mg/kg", "1 mg / kg"),
        ("2.5mg/5mL", "2.5 mg/5 mL"),
        ("50mcg/hr", "50 mcg/hr"),
        ("500mg/day", "500 mg per day"),
        ("1 unit-2 units", "1-2 units"),
        ("1 g-2 grams", "1-2 g"),
        ("5 µg-10 μg", "5-10 mcg"),
        ("500mg+125mg", "500 mg + 125 mg"),
        ("500 mg + 125-250mg", "500 mg + 125-250 mg"),
        ("1 mg + 2mg/mL", "1 mg + 2 mg/mL"),
    ],
)
def test_doses_with_more_after_the_unit_still_normalize_spacing(dose, same):
    assert normalize_dose(dose) == normalize_dose(same)


@pytest.mark.parametrize(
    ("dose", "other"), [("1 mg-2 mcg", "1 mg"), ("500 mg + 125 mg", "500 mg")]
)
def test_a_second_amount_is_not_dropped(dose, other):
    assert normalize_dose(dose) != normalize_dose(other)


def test_comma_after_a_word_does_not_hide_the_dose():
    assert normalize_dose("metformin,500 mg") == "500 mg"


def test_find_frequency_returns_none_without_a_schedule():
    assert find_frequency("for blood pressure.") is None


def test_normalize_name_ignores_case_and_punctuation():
    assert normalize_name("  Insulin  Glargine. ") == "insulin glargine"
