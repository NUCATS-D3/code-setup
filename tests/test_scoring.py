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


def test_empty_gold_and_prediction_is_exact():
    assert score_example([], []).exact


def test_parse_error_is_never_exact():
    # A refusal on a note with no medications parses to [], which matches empty gold.
    score = score_example([], [], parse_error="not JSON")
    assert not score.exact
    assert error_types(score) == ["parse_error"]
    assert aggregate([score])["exact_match_rate"] == 0.0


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
