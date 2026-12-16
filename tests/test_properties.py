"""Properties that must hold for any input, checked with Hypothesis.

Example tests pin down known cases; these state the rules the scorer depends on.
Run a longer, random search with ``HYPOTHESIS_PROFILE=explore uv run pytest tests/test_properties.py``.
"""

import json
import random

from hypothesis import example, given
from hypothesis import strategies as st

from code_setup.medeval.dataset import Medication as M
from code_setup.medeval.extractors import parse_response
from code_setup.medeval.normalize import (
    normalize_dose,
    normalize_frequency,
    normalize_name,
)
from code_setup.medeval.scoring import score_example

# Words that appear in doses and frequencies, so generated phrases hit the regexes
# far more often than random text would.
_TOKENS = [
    "mg", "mcg", "µg", "units", "u", "IU", "puffs", "g", "grams", "mL", "/", "-", "–", ".",
    ",", "0", ".5", "1", "2", "10", "1,000", "0.50", "twice", "three times", "2x", "3 times",
    "daily", "weekly", "a", "per", "day", "week", "q", "q4", "h", "hrs", "hours", "every",
    "4", "to", "6", "as", "needed", "prn", "PRN", "bid", "b.i.d.", "tid", "at", "bedtime",
    "nightly", "morning", "then", "for", "pain",
    # Hyphenated and comma forms, which joining with spaces would never produce.
    "twice-daily", "three-times-daily", "x2", "1,5", "1e3", "mg/kg", "/kg", "kg", "/hr", "hr",
    "mg-100", "5 mL",
    # Frequency spellings from code-setup-7k7.15.
    "night", "evening", "hs", "HS", "h.s.", "qpm", "qod", "other", "6hrs", "q6–8h", "and",
    "up", "qday", "qweek",
]  # fmt: skip
phrases = st.lists(st.sampled_from(_TOKENS), min_size=1, max_size=8).map(" ".join)
texts = st.one_of(phrases, st.text(max_size=40))

# Few names, doses and frequencies, so same-name collisions and ties are common.
medications = st.lists(
    st.builds(
        M,
        st.sampled_from(["insulin", "aspirin"]),
        st.one_of(st.none(), st.sampled_from(["10 units", "20 units", "81 mg"])),
        st.one_of(st.none(), st.sampled_from(["qam", "qhs", "daily"])),
    ),
    max_size=5,
)


def _counts(score):
    return (
        score.name_matches,
        score.strict_matches,
        score.dose_correct,
        score.frequency_correct,
        score.exact,
        sorted(json.dumps(e, sort_keys=True) for e in score.errors),
    )


@example("1 μg")  # Greek mu, not the micro sign µ
@example("İ")  # lowercases to i plus a combining dot
@example("1 ıu")  # dotless i and long s match the unit regex case-insensitively
@example("2 unitſ")
@given(texts)
def test_normalizing_twice_changes_nothing(text):
    # Gold labels are stored normalized; scoring assumes they stay fixed.
    for normalize in (normalize_dose, normalize_frequency, normalize_name):
        once = normalize(text)
        if once is not None:
            assert normalize(once) == once


@example(  # the tie the first Hypothesis run found
    gold=[M("insulin", "10 units", "qhs"), M("insulin", "20 units", "qam"), M("insulin", "10 units", "qam")],
    predicted=[M("insulin", "10 units", "qam"), M("insulin", "10 units", "qam")],
    rng=random.Random(0),
)
@example(  # equivalent spellings must not change which one is reported as missed
    gold=[M("Insulin"), M("insulin")], predicted=[M("insulin")], rng=random.Random(1)
)
@given(medications, medications, st.randoms())
def test_score_does_not_depend_on_list_order(gold, predicted, rng):
    shuffled_gold, shuffled_predicted = gold[:], predicted[:]
    rng.shuffle(shuffled_gold)
    rng.shuffle(shuffled_predicted)
    assert _counts(score_example(gold, predicted)) == _counts(
        score_example(shuffled_gold, shuffled_predicted)
    )


def _best_pairing(gold, predicted):
    """(strict, name matches, correct fields) of the best pairing, by brute force.

    Tries every way to give each gold medication either nothing or a distinct
    prediction with the same normalized name, and keeps the lexicographic maximum.
    """
    keys = lambda m: (normalize_name(m.name), normalize_dose(m.dose), normalize_frequency(m.frequency))
    gold_keys = [keys(g) for g in gold]
    pred_keys = [keys(p) for p in predicted]

    def best(i, used):
        if i == len(gold_keys):
            return (0, 0, 0)
        options = [best(i + 1, used)]  # leave gold i unpaired
        g_name, g_dose, g_freq = gold_keys[i]
        for j, (p_name, p_dose, p_freq) in enumerate(pred_keys):
            if j in used or p_name != g_name:
                continue
            strict, names, fields = best(i + 1, used | {j})
            dose_ok, freq_ok = p_dose == g_dose, p_freq == g_freq
            options.append((strict + (dose_ok and freq_ok), names + 1, fields + dose_ok + freq_ok))
        return max(options)

    return best(0, frozenset())


small_medications = st.lists(
    st.builds(
        M,
        st.sampled_from(["insulin", "aspirin"]),
        st.sampled_from(["10 units", "20 units", "30 units"]),
        st.sampled_from(["qam", "qhs", "daily"]),
    ),
    max_size=4,
)


@example(  # greedy pairing on dose first gets 1 correct field; the best pairing gets 2
    gold=[M("insulin", "10 units", "qam"), M("insulin", "20 units", "qhs")],
    predicted=[M("insulin", "10 units", "qhs"), M("insulin", "30 units", "qam")],
)
@given(small_medications, small_medications)
def test_same_name_pairing_maximizes_correct_fields(gold, predicted):
    score = score_example(gold, predicted)
    strict, names, fields = _best_pairing(gold, predicted)
    assert score.strict_matches == strict
    assert score.name_matches == names
    assert score.dose_correct + score.frequency_correct == fields


@given(medications)
def test_gold_scored_against_itself_is_exact(gold):
    score = score_example(gold, gold)
    assert score.exact
    assert score.errors == []


@given(medications, medications)
def test_match_counts_stay_in_bounds(gold, predicted):
    score = score_example(gold, predicted)
    assert score.strict_matches <= score.name_matches <= min(len(gold), len(predicted))
    assert score.dose_correct <= score.name_matches
    assert score.frequency_correct <= score.name_matches


_AMOUNTS = ["1", "2", "10", "0.5", ".5", "2.5", "50", "1,000", "12,500"]
_DOSE_UNITS = ["mg", "mcg", "µg", "units", "u", "IU", "g", "mL"]
doses = st.builds(
    lambda amount, upper, space, unit: f"{amount}{upper}{space}{unit}",
    st.sampled_from(_AMOUNTS),
    st.one_of(st.just(""), st.sampled_from(_AMOUNTS).map(lambda a: f"-{a}")),
    st.sampled_from(["", " "]),
    st.sampled_from(_DOSE_UNITS),
)


@example(dose="1 mg", per="/kg")
@example(dose="50 mcg", per="/hr")
@given(doses, st.sampled_from(["/kg", "/hr", "/ kg", " / hr", "/KG", "/h"]))
def test_dose_denominator_changes_the_dose(dose, per):
    # "1 mg/kg" and "1 mg" are different doses; merging them scores a wrong dose correct.
    assert normalize_dose(dose + per) != normalize_dose(dose)


@example(whole="1", frac="5")
@given(
    st.integers(1, 999).map(str),
    st.text("0123456789", min_size=1, max_size=5).filter(lambda s: len(s) != 3),
)
def test_comma_not_followed_by_three_digits_is_not_dropped(whole, frac):
    # "1,5 mg" may be 1.5 mg; only ",ddd" groups are thousands separators.
    assert normalize_dose(f"{whole},{frac} mg") != normalize_dose(f"{whole}{frac} mg")


@given(st.integers(1, 999), st.integers(0, 999))
def test_thousands_comma_is_ignored(high, low):
    assert normalize_dose(f"{high},{low:03d} mg") == normalize_dose(f"{high}{low:03d} mg")


@given(
    st.sampled_from(["twice", "three times", "four times", "2 times", "3x"]),
    st.sampled_from(["daily", "weekly"]),
)
def test_hyphens_in_a_frequency_do_not_change_it(count, adverb):
    spaced = f"{count} {adverb}"
    assert normalize_frequency(f"{count}-{adverb}") == normalize_frequency(spaced)
    assert normalize_frequency(spaced.replace(" ", "-")) == normalize_frequency(spaced)


@example("every night")
@example("every evening")
@example("every 6hrs")
@example("q6–8h")
@example("every 4 – 6 hours")
@example("every morning and night")
@example("up to 4 times daily as needed")
@example("qod")
@given(phrases)
def test_frequency_normalization_is_idempotent(text):
    once = normalize_frequency(text)
    if once is not None:
        assert normalize_frequency(once) == once


_ROUTES = [" po", " PO", " iv", " IV", " per os", " per mouth", " per tube"]


@example(dose="500 mg", per="", route=" per os")
@example(dose="1 mg", per="/kg", route=" iv")
@given(doses, st.sampled_from(["", "/kg", "/day", "/hr", "/5 mL"]), st.sampled_from(_ROUTES))
def test_trailing_route_word_does_not_change_the_dose(dose, per, route):
    # A route ("PO", "IV", "per os") says how, not how much.
    assert normalize_dose(dose + per + route) == normalize_dose(dose + per)


@given(medications)
def test_parse_round_trips_serialized_medications(meds):
    raw = json.dumps({"medications": [m.to_dict() for m in meds]})
    assert parse_response(raw) == meds
