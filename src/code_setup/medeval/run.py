"""Run an extractor over the evaluation set and log the run to MLflow."""

import contextlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

import mlflow

from .dataset import DATASET_NAME, DATASET_VERSION, Example, dataset_sha256
from .extractors import Extractor
from .scoring import aggregate, score_example

DEFAULT_EXPERIMENT = "med-extraction-eval"
# This many API errors in a row means the endpoint itself is broken (wrong host,
# DNS, an outage), so the run stops instead of failing every note.
MAX_CONSECUTIVE_API_ERRORS = 3


@dataclass
class EvalResult:
    run_id: str
    metrics: dict[str, float]
    rows: list[dict]


# git runs here, so the tags describe this repository wherever the CLI is started.
_HERE = Path(__file__).resolve().parent


def _git_tags() -> dict[str, str]:
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL, cwd=_HERE
        ).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL, cwd=_HERE
        ).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return {}
    return {"git.commit": commit, "git.dirty": str(bool(dirty)).lower()}


def run_eval(
    examples: list[Example],
    extractor: Extractor,
    *,
    split: str,
    experiment: str = DEFAULT_EXPERIMENT,
    run_name: str | None = None,
    final: bool = False,
) -> EvalResult:
    """Score ``extractor`` on ``examples`` and log everything to one MLflow run.

    The tracking server comes from ``MLFLOW_TRACKING_URI`` (or a URI set with
    ``mlflow.set_tracking_uri`` before calling). The test split is reserved for the
    agreed final evaluation and needs ``final=True``.

    After ``MAX_CONSECUTIVE_API_ERRORS`` endpoint failures in a row, or any
    exception from the extractor, the run is left FAILED with ``complete=false``
    and the notes finished so far, and the error is raised.
    """
    if split == "test" and not final:
        raise ValueError("the test split is for the final evaluation; pass final=True")
    if final and split != "test":
        raise ValueError("final=True is only for the test split")
    if not examples:
        raise ValueError("no examples to evaluate")
    if (splits := {e.split for e in examples}) != {split}:
        raise ValueError(f"split={split!r} but the examples come from {sorted(splits)}")
    # Fail on an unreachable tracking server before paying for any model calls.
    mlflow.set_experiment(experiment)
    rows, scores = [], []
    tokens = {"prompt_tokens": 0, "completion_tokens": 0}
    with mlflow.start_run(run_name=run_name) as run:
        mlflow.log_params(
            {
                **extractor.params(),
                "dataset": f"{DATASET_NAME}-{DATASET_VERSION}",
                "dataset_sha256": dataset_sha256()[:12],
                "split": split,
                "n_examples": len(examples),
            }
        )
        tags = {
            "dataset.synthetic": "true",
            "final": str(final).lower(),
            "complete": "false",
            **_git_tags(),
        }
        if issue := os.environ.get("BEADS_ISSUE_ID"):
            tags["beads.issue"] = issue
        mlflow.set_tags(tags)
        if prompt := getattr(extractor, "prompt", None):
            mlflow.log_text(prompt, "prompt.txt")
        if reset := getattr(extractor, "reset_model_versions", None):
            reset()
        failed_in_a_row = 0
        try:
            for example in examples:
                extraction = extractor.extract(example.text)
                failed_in_a_row = failed_in_a_row + 1 if extraction.endpoint_failure else 0
                if failed_in_a_row >= MAX_CONSECUTIVE_API_ERRORS:
                    raise RuntimeError(
                        f"{failed_in_a_row} notes in a row could not reach the model; stopping. "
                        f"Last: {extraction.error}"
                    )
                for key in tokens:
                    tokens[key] += extraction.usage.get(key, 0)
                score = score_example(
                    list(example.medications),
                    extraction.medications,
                    extraction.error,
                    extraction.error_type,
                )
                scores.append(score)
                rows.append(
                    {
                        "id": example.id,
                        "text": example.text,
                        "gold": [m.to_dict() for m in example.medications],
                        "predicted": [m.to_dict() for m in extraction.medications],
                        "exact": score.exact,
                        "errors": score.errors,
                        "raw": extraction.raw,
                        "latency_s": round(extraction.latency_s, 3),
                    }
                )
        except BaseException:
            # Keep the notes already paid for; the run ends as FAILED with
            # complete=false. A logging failure here must not hide the real error.
            with contextlib.suppress(Exception):
                _log_rows(rows)
            with contextlib.suppress(Exception):
                _tag_model_versions(extractor)
            raise
        _log_rows(rows)
        _tag_model_versions(extractor)

        metrics = aggregate(scores)
        for error_type in ("parse_error", "api_error"):
            metrics[f"{error_type}s"] = float(
                sum(1 for r in rows if any(e["type"] == error_type for e in r["errors"]))
            )
        metrics["mean_latency_s"] = sum(r["latency_s"] for r in rows) / len(rows)
        metrics.update({key: float(count) for key, count in tokens.items()})
        mlflow.log_metrics(metrics)
        # Every note failing (say, a deployment that rejects each request) is not a result.
        mlflow.set_tag("complete", str(metrics["api_errors"] < len(rows)).lower())
    return EvalResult(run_id=run.info.run_id, metrics=metrics, rows=rows)


def _tag_model_versions(extractor: Extractor) -> None:
    if versions := getattr(extractor, "model_versions", None):
        mlflow.set_tag("model.version", ", ".join(sorted(versions)))


def _log_rows(rows: list[dict]) -> None:
    mlflow.log_dict({"examples": rows}, "predictions.json")
    mlflow.log_dict(
        {"errors": [{"id": r["id"], **e} for r in rows for e in r["errors"]]},
        "errors.json",
    )


def load_predictions(run_id: str) -> dict[str, dict]:
    data = mlflow.artifacts.load_dict(f"runs:/{run_id}/predictions.json")
    return {row["id"]: row for row in data["examples"]}
