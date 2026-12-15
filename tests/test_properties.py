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
from code_setup.medeval.normalize import normalize_dose, normalize_frequency, normalize_name
from code_setup.medeval.scoring import score_example

# Words that appear in doses and frequencies, so generated phrases hit the regexes
# far more often than random text would.
_TOKENS = [
    "mg", "mcg", "µg", "units", "u", "IU", "puffs", "g", "grams", "mL", "/", "-", "–", ".",
    ",", "0", ".5", "1", "2", "10", "1,000", "0.50", "twice", "three times", "2x", "3 times",
    "daily", "weekly", "a", "per", "day", "week", "q", "q4", "h", "hrs", "hours", "every",
    "4", "to", "6", "as", "needed", "prn", "PRN", "bid", "b.i.d.", "tid", "at", "bedtime",
    "nightly", "morning", "then", "for", "pain",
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


@given(medications)
def test_parse_round_trips_serialized_medications(meds):
    raw = json.dumps({"medications": [m.to_dict() for m in meds]})
    assert parse_response(raw) == meds
