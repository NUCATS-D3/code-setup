"""Compare predicted medications with the gold labels.

A prediction matches a gold medication when their normalized names are equal.
A match is *strict* when the normalized dose and frequency are equal as well.
"""

import itertools
import math
from collections import Counter
from dataclasses import dataclass, field

from .dataset import Medication
from .normalize import normalize_dose, normalize_frequency, normalize_name


@dataclass
class ExampleScore:
    gold: int = 0
    predicted: int = 0
    name_matches: int = 0
    strict_matches: int = 0
    dose_correct: int = 0
    frequency_correct: int = 0
    error: str | None = None
    errors: list[dict] = field(default_factory=list)

    @property
    def exact(self) -> bool:
        return self.error is None and self.strict_matches == self.gold == self.predicted


def _key(m: Medication) -> tuple:
    return (
        normalize_name(m.name),
        normalize_dose(m.dose),
        normalize_frequency(m.frequency),
    )


def _sort_key(key: tuple) -> tuple:
    return tuple((value is None, value or "") for value in key)


# Same-name groups with up to this many possible pairings are searched in full;
# larger ones (a model repeating one name many times) fall back to a greedy pass.
_MAX_PAIRINGS = 720


def _agreeing(g: tuple, p: tuple) -> int:
    return (g[1] == p[1]) + (g[2] == p[2])


def _pair_same_name(gold: list[tuple[int, tuple]], predicted: list[tuple]) -> list[tuple]:
    """Pair same-name medications so the most doses and frequencies agree.

    Both lists are sorted, and the first best pairing wins, so ties are broken the
    same way whatever order the inputs came in. Returns (gold index, prediction) pairs.
    """
    k = min(len(gold), len(predicted))
    if math.perm(max(len(gold), len(predicted)), k) > _MAX_PAIRINGS:
        pairs, left = [], list(predicted)
        for min_agreeing in (1, 0):
            for i, g in gold:
                if any(j == i for j, _ in pairs):
                    continue
                hit = next((q for q in left if _agreeing(g, q) >= min_agreeing), None)
                if hit is not None:
                    left.remove(hit)
                    pairs.append((i, hit))
        return pairs
    if len(gold) <= len(predicted):
        options = ([(i, q) for (i, _), q in zip(gold, perm)] for perm in itertools.permutations(predicted, k))
    else:
        options = ([(i, q) for (i, _), q in zip(perm, predicted)] for perm in itertools.permutations(gold, k))
    keys = dict(gold)
    return max(options, key=lambda pairs: sum(_agreeing(keys[i], q) for i, q in pairs))


def score_example(
    gold: list[Medication],
    predicted: list[Medication],
    error: str | None = None,
    error_type: str = "parse_error",
) -> ExampleScore:
    """Score one note. ``error`` is why extraction failed; such a note is never exact."""
    score = ExampleScore(gold=len(gold), predicted=len(predicted), error=error)
    if error:
        score.errors.append({"type": error_type, "detail": error})
    gold_keys = [_key(g) for g in gold]
    unmatched = sorted((_key(p) for p in predicted), key=_sort_key)
    # Pair exact matches first, then, within each name, the pairing of what is left
    # with the most agreeing doses and frequencies (_pair_same_name). Both lists are
    # walked in sorted order, so ties are broken the same way whatever order the model
    # or the labels list them in; gold also sorts by raw spelling, so equivalent labels
    # ("Insulin", "insulin") tie-break the same way.
    gold_order = sorted(
        range(len(gold)),
        key=lambda i: (_sort_key(gold_keys[i]), _sort_key((gold[i].name, gold[i].dose, gold[i].frequency))),
    )
    pairs: dict[int, tuple] = {}
    for i in gold_order:
        if gold_keys[i] in unmatched:
            unmatched.remove(gold_keys[i])
            pairs[i] = gold_keys[i]
    # What is left of each name is paired so the most doses and frequencies agree.
    for name in sorted({k[0] for k in gold_keys}, key=lambda n: (n is None, n or "")):
        group = [(i, gold_keys[i]) for i in gold_order if i not in pairs and gold_keys[i][0] == name]
        candidates = [p for p in unmatched if p[0] == name]
        for i, hit in _pair_same_name(group, candidates):
            unmatched.remove(hit)
            pairs[i] = hit
    for i, g in enumerate(gold):
        g_name, g_dose, g_freq = gold_keys[i]
        hit = pairs.get(i)
        if hit is None:
            score.errors.append({"type": "missed", "gold": g.to_dict()})
            continue
        score.name_matches += 1
        _, p_dose, p_freq = hit
        score.dose_correct += p_dose == g_dose
        score.frequency_correct += p_freq == g_freq
        if p_dose == g_dose and p_freq == g_freq:
            score.strict_matches += 1
        if p_dose != g_dose:
            score.errors.append(
                {"type": "wrong_dose", "name": g_name, "gold": g_dose, "predicted": p_dose}
            )
        if p_freq != g_freq:
            score.errors.append(
                {"type": "wrong_frequency", "name": g_name, "gold": g_freq, "predicted": p_freq}
            )
    for name, dose, freq in unmatched:
        score.errors.append(
            {"type": "spurious", "predicted": {"name": name, "dose": dose, "frequency": freq}}
        )
    return score


def _ratio(numerator: int, denominator: int, empty: float = 1.0) -> float:
    return numerator / denominator if denominator else empty


def _f1(precision: float, recall: float) -> float:
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def aggregate(scores: list[ExampleScore]) -> dict[str, float]:
    gold = sum(s.gold for s in scores)
    predicted = sum(s.predicted for s in scores)
    names = sum(s.name_matches for s in scores)
    strict = sum(s.strict_matches for s in scores)
    metrics = {
        "name_precision": _ratio(names, predicted),
        "name_recall": _ratio(names, gold),
        "strict_precision": _ratio(strict, predicted),
        "strict_recall": _ratio(strict, gold),
        # Undefined (NaN) when no name matched: there is no dose or frequency to judge.
        "dose_accuracy": _ratio(sum(s.dose_correct for s in scores), names, math.nan),
        "frequency_accuracy": _ratio(sum(s.frequency_correct for s in scores), names, math.nan),
        "exact_match_rate": _ratio(sum(s.exact for s in scores), len(scores)),
    }
    metrics["name_f1"] = _f1(metrics["name_precision"], metrics["name_recall"])
    metrics["strict_f1"] = _f1(metrics["strict_precision"], metrics["strict_recall"])
    counts = Counter(e["type"] for s in scores for e in s.errors)
    for error_type in ("missed", "spurious", "wrong_dose", "wrong_frequency"):
        metrics[f"errors_{error_type}"] = float(counts[error_type])
    return metrics
