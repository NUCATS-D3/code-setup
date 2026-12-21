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


@pytest.mark.parametrize("raw", ["every night", "nightly", "at bedtime", "HS", "h.s.", "Every Night"])
def test_bedtime_spellings_equal_qhs(raw):
    assert normalize_frequency(raw) == normalize_frequency("qhs") == "qhs"


@pytest.mark.parametrize("raw", ["every evening", "in the evening", "qpm", "QPM", "q.p.m."])
def test_evening_spellings_agree_and_differ_from_bedtime_and_morning(raw):
    # Evening is not bedtime, and not morning: never merge them.
    assert normalize_frequency(raw) == normalize_frequency("every evening")
    assert normalize_frequency(raw) == normalize_frequency("qpm")
    assert normalize_frequency(raw) != normalize_frequency("qhs")
    assert normalize_frequency(raw) != normalize_frequency("qam")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("every 6hrs", "q6h"),
        ("every 6 hrs", "q6h"),
        ("every 6hr", "q6h"),
        ("q6h", "q6h"),
        ("q 6 h", "q6h"),
        ("q6–8h", "q6-8h"),
        ("q 6 – 8 h", "q6-8h"),
        ("every 4 – 6 hours", "q4-6h"),
        ("every 4–6 hours", "q4-6h"),
        ("every 4-6hrs", "q4-6h"),
    ],
)
def test_hourly_spellings_and_en_dash_ranges(raw, expected):
    assert normalize_frequency(raw) == expected


def test_every_other_day_is_not_daily():
    assert normalize_frequency("qod") == normalize_frequency("every other day")
    assert normalize_frequency("QOD") == normalize_frequency("q.o.d.")
    assert normalize_frequency("qod") == normalize_frequency("QOD")
    assert normalize_frequency("qod") != normalize_frequency("daily")
    assert normalize_frequency("every other day") != normalize_frequency("daily")


def test_qday_and_qweek_codes():
    assert normalize_frequency("qday") == normalize_frequency("daily")
    assert normalize_frequency("qweek") == normalize_frequency("weekly")


@pytest.mark.parametrize("raw", ["every morning and night", "morning and evening"])
def test_morning_and_night_is_twice_daily(raw):
    assert normalize_frequency(raw) == normalize_frequency("bid")
    assert normalize_frequency(raw) != normalize_frequency("qam")


def test_up_to_n_times_as_needed_is_a_cap_not_a_schedule():
    # "up to 4 times daily as needed" is a maximum, not "four times daily as needed".
    capped = normalize_frequency("up to 4 times daily as needed")
    assert capped != normalize_frequency("four times daily as needed")
    assert capped != normalize_frequency("qid prn")
    # Same treatment as "as needed up to 3 per day": keeping the cleaned text is fine.
    assert normalize_frequency("Up to 4 times  daily as needed") == capped
    assert normalize_frequency(capped) == capped


def test_as_needed_up_to_3_per_day_is_kept_as_written():
    # Guard: already true, must stay true.
    assert normalize_frequency("as needed up to 3 per day") == "as needed up to 3 per day"


@pytest.mark.parametrize("dose", ["500 mg & 125 mg", "500 mg and 125 mg", "500mg+125mg"])
def test_combination_joiners_agree(dose):
    assert normalize_dose(dose) == normalize_dose("500 mg + 125 mg")


@pytest.mark.parametrize(
    ("dose", "same"),
    [
        ("50 mcg/h", "50 mcg/hr"),
        ("50 mcg/hour", "50 mcg/hr"),
        ("50 mcg per hour", "50 mcg/hr"),
        ("50 mcg per hr", "50 mcg/hr"),
        ("2 mg/kg/d", "2 mg/kg/day"),
        ("500 mg/d", "500 mg/day"),
    ],
)
def test_time_denominator_spellings_agree(dose, same):
    assert normalize_dose(dose) == normalize_dose(same)


@pytest.mark.parametrize(
    ("dose", "same"),
    [
        ("500 mg per tube", "500 mg"),
        ("500 mg per os", "500 mg"),
        ("500 mg per mouth", "500 mg"),
        ("500 mg PO", "500 mg"),  # guard: already passes
        ("1 mg/kg IV", "1 mg/kg"),
        ("1 mg/kg iv", "1 mg/kg"),
        ("2 mg/kg/day PO", "2 mg/kg/day"),
        ("1 mg/kg per os", "1 mg/kg"),
    ],
)
def test_route_words_do_not_change_the_dose(dose, same):
    assert normalize_dose(dose) == normalize_dose(same)


@pytest.mark.parametrize(
    ("dose", "other"),
    [
        ("1 mg/kg", "1 mg"),
        ("2.5 mg/5 mL", "2.5 mg"),
        ("500 mg + 125 mg", "500 mg"),
        ("500 mg & 125 mg", "500 mg"),
        ("500 mg and 125 mg", "500 mg"),
        ("50 mcg per hour", "50 mcg"),
        ("2 mg/kg/d", "2 mg/kg"),
    ],
)
def test_new_spellings_keep_doses_apart(dose, other):
    # Guards: making spellings agree must not merge different doses.
    assert normalize_dose(dose) != normalize_dose(other)


def test_comma_after_a_word_does_not_hide_the_dose():
    assert normalize_dose("metformin,500 mg") == "500 mg"


def test_find_frequency_returns_none_without_a_schedule():
    assert find_frequency("for blood pressure.") is None


def test_normalize_name_ignores_case_and_punctuation():
    assert normalize_name("  Insulin  Glargine. ") == "insulin glargine"


def test_a_cap_next_to_a_schedule_keeps_the_schedule():
    assert normalize_frequency("every 4-6 hours as needed, up to 4 times a day") == "q4-6h prn"
    assert normalize_frequency("up to 4 times daily as needed") == "up to 4 times daily as needed"


@pytest.mark.parametrize(
    "spelling", ["every morning and in the evening", "every evening and morning", "night and morning"]
)
def test_mixed_morning_and_evening_wording_is_twice_daily(spelling):
    assert normalize_frequency(spelling) == "bid"


def test_hs_prefixed_lab_names_are_not_bedtime():
    assert find_frequency("hs-CRP was elevated") is None
    assert find_frequency("hs-troponin negative") is None


@pytest.mark.parametrize(
    ("dose", "other"),
    [("100 mg per sq m", "100 mg"), ("100 mg/sq m", "100 mg"), ("1 drop OS", "1 drop OD")],
)
def test_body_surface_area_and_eyes_are_not_routes(dose, other):
    assert normalize_dose(dose) != normalize_dose(other)


@pytest.mark.parametrize("dose", ["500 mg per G-tube", "500 mg per J tube", "500 mg via NG tube"])
def test_named_feeding_tubes_are_routes(dose):
    assert normalize_dose(dose) == normalize_dose("500 mg")


TAPERS = ["BID x 7 days then daily", "twice daily for a week, then once daily", "q6h then q8h"]


@pytest.mark.parametrize("raw", TAPERS)
def test_a_taper_is_kept_as_written(raw):
    # A schedule on both sides of "then" is a step change: neither step is the answer.
    normalized = normalize_frequency(raw)
    assert normalized == " ".join(raw.lower().split())
    assert normalized not in ("bid", "daily", "q6h", "q8h")


@pytest.mark.parametrize("raw", TAPERS)
def test_a_taper_differs_from_each_of_its_steps(raw):
    first, second = (normalize_frequency(part) for part in raw.split("then"))
    assert normalize_frequency(raw) != first
    assert normalize_frequency(raw) != second


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # A course that ends is not a taper (dev note d16's gold frequency is "daily").
        ("daily for 5 days, then stop", "daily"),
        ("daily, then reassess", "daily"),
    ],
)
def test_then_without_a_second_schedule_is_not_a_taper(raw, expected):
    assert normalize_frequency(raw) == expected


@pytest.mark.parametrize("raw", [*TAPERS, "daily for 5 days, then stop", "daily, then reassess"])
def test_normalizing_a_then_frequency_twice_changes_nothing(raw):
    once = normalize_frequency(raw)
    assert normalize_frequency(once) == once


@pytest.mark.parametrize("taper", ["daily then as needed", "bid x 7 days, then prn"])
def test_a_switch_to_as_needed_is_kept_as_written(taper):
    assert normalize_frequency(taper) == " ".join(taper.lower().split())
    assert normalize_frequency(taper) != normalize_frequency("daily as needed")


def test_a_dose_change_on_the_same_schedule_is_not_a_taper():
    assert normalize_frequency("1 tab bid then 2 tabs bid") == "bid"


def test_mixed_fraction_preserves_whole_number_and_normalizes_spacing():
    assert normalize_dose("1  1 / 2mg PO") == "1 1/2 mg"
    assert normalize_dose("1⁄2 mg") == "1/2 mg"


def test_unsupported_counts_stay_distinct():
    assert normalize_frequency("5 times daily") != normalize_frequency("6 times daily")
    assert normalize_frequency("4 times weekly PRN") == "4 times weekly prn"


def test_extra_spaces_do_not_change_a_known_count():
    assert normalize_frequency("2  times daily") == "bid"


@pytest.mark.parametrize(
    ("raw", "same"),
    [
        ("1x daily", "daily"),
        ("1 x weekly", "weekly"),
        ("1 times daily", "daily"),
    ],
)
def test_once_per_period_count_equals_the_uncounted_period(raw, same):
    assert normalize_frequency(raw) == normalize_frequency(same) == same
