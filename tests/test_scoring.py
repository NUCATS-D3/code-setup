import math

import pytest

from code_setup.medeval.dataset import Medication as M
from code_setup.medeval.scoring import aggregate, score_example


def error_types(score):
    return sorted(e["type"] for e in score.errors)


def test_equivalent_spellings_score_as_exact():
    score = score_example([M("metformin", "500 mg", "bid")], [M("Metformin", "500mg", "twice daily")])
    assert score.exact
    assert score.errors == []


def test_missed_and_spurious():
    score = score_example([M("metformin", "500 mg", "bid")], [M("insulin", None, None)])
    assert not score.exact
    assert error_types(score) == ["missed", "spurious"]


def test_wrong_dose_counts_name_but_not_strict():
    score = score_example([M("sertraline", "100 mg", "daily")], [M("sertraline", "50 mg", "daily")])
    assert (score.name_matches, score.strict_matches) == (1, 0)
    assert error_types(score) == ["wrong_dose"]


def test_each_prediction_matches_at_most_one_gold():
    gold = [M("aspirin", "81 mg", "daily")]
    score = score_example(gold, [M("aspirin", "81 mg", "daily"), M("aspirin", "81 mg", "daily")])
    assert (score.name_matches, score.predicted) == (1, 2)
    assert error_types(score) == ["spurious"]


def test_same_name_medications_pair_by_dose_and_frequency_not_order():
    gold = [M("insulin", "10 units", "qam"), M("insulin", "20 units", "qhs")]
    score = score_example(gold, list(reversed(gold)))
    assert score.exact
    assert score.errors == []


def test_same_name_partial_match_pairs_with_the_closest_gold():
    gold = [M("insulin", "10 units", "qam"), M("insulin", "20 units", "qhs")]
    predicted = [M("insulin", "20 units", "qam"), M("insulin", "10 units", "qam")]
    score = score_example(gold, predicted)
    assert (score.name_matches, score.strict_matches) == (2, 1)
    assert error_types(score) == ["wrong_frequency"]


def test_same_name_partial_matches_maximize_correct_fields():
    # Greedy pairing takes 10u qam <-> 10u qhs (dose right) and leaves 20u qhs <-> 30u qam
    # (both wrong): 1 correct field. Pairing by frequency instead gets 2.
    gold = [M("insulin", "10 units", "qam"), M("insulin", "20 units", "qhs")]
    predicted = [M("insulin", "10 units", "qhs"), M("insulin", "30 units", "qam")]
    score = score_example(gold, predicted)
    assert (score.name_matches, score.strict_matches) == (2, 0)
    assert (score.dose_correct, score.frequency_correct) == (0, 2)
    assert error_types(score) == ["wrong_dose", "wrong_dose"]


def test_empty_gold_and_prediction_is_exact():
    assert score_example([], []).exact


def test_parse_error_is_never_exact():
    # A refusal on a note with no medications parses to [], which matches empty gold.
    score = score_example([], [], error="not JSON")
    assert not score.exact
    assert error_types(score) == ["parse_error"]
    assert aggregate([score])["exact_match_rate"] == 0.0


def test_dose_and_frequency_accuracy_are_undefined_without_name_matches():
    metrics = aggregate([score_example([M("metformin", "500 mg", "bid")], [])])
    assert math.isnan(metrics["dose_accuracy"])
    assert math.isnan(metrics["frequency_accuracy"])
    assert metrics["strict_f1"] == 0.0


def test_aggregate_metrics():
    scores = [
        score_example([M("a", "1 mg", "daily")], [M("a", "1 mg", "daily")]),
        score_example([M("b", "2 mg", "bid")], [M("b", "3 mg", "bid"), M("c")]),
    ]
    metrics = aggregate(scores)
    assert metrics["name_precision"] == pytest.approx(2 / 3)
    assert metrics["name_recall"] == 1.0
    assert metrics["strict_recall"] == 0.5
    assert metrics["dose_accuracy"] == 0.5
    assert metrics["exact_match_rate"] == 0.5
    assert metrics["errors_spurious"] == 1.0


def test_large_same_name_groups_use_the_greedy_fallback_consistently():
    # 7 x 7 same-name items with no exact match have 5040 pairings, more than the
    # full search allows. The predicted doses never occur in gold.
    freqs = ["qam", "qhs", "daily"]
    gold = [M("insulin", ["10 units", "20 units", "30 units"][i % 3], freqs[i % 2]) for i in range(7)]
    predicted = [M("insulin", ["40 units", "50 units"][i % 2], freqs[i % 3]) for i in range(7)]
    score = score_example(gold, predicted)
    assert (score.name_matches, score.strict_matches, score.dose_correct) == (7, 0, 0)
    # Gold has 4 qam and 3 qhs; predictions have 3 qam and 2 qhs, so at most 5 agree.
    assert score.frequency_correct == 5
    shuffled = score_example(gold[::-1], predicted[3:] + predicted[:3])
    assert (shuffled.strict_matches, shuffled.dose_correct, shuffled.frequency_correct) == (
        score.strict_matches,
        score.dose_correct,
        score.frequency_correct,
    )
    assert sorted(map(str, shuffled.errors)) == sorted(map(str, score.errors))


@pytest.mark.parametrize("dose", ["1/2 mg", "1 1/2 mg", "1 / 2 mg"])
def test_fraction_is_not_its_denominator(dose):
    score = score_example([M("warfarin", dose)], [M("warfarin", "2 mg")])
    assert not score.exact
    assert error_types(score) == ["wrong_dose"]


@pytest.mark.parametrize(
    ("schedule", "period"),
    [
        ("5 times daily", "daily"),
        ("4 times weekly", "weekly"),
        ("5x daily", "daily"),
        ("four-times-weekly", "weekly"),
        ("x 5 daily prn", "daily prn"),
    ],
)
def test_frequency_multiplier_is_not_dropped(schedule, period):
    score = score_example([M("aspirin", frequency=schedule)], [M("aspirin", frequency=period)])
    assert not score.exact
    assert error_types(score) == ["wrong_frequency"]
