import argparse
import os
import sys
import urllib.request

import mlflow

from .dataset import load_examples
from .extractors import DEFAULT_PROMPT, PROMPTS, BaselineExtractor, LLMExtractor
from .run import DEFAULT_EXPERIMENT, load_predictions, run_eval

HEADLINE = (
    "strict_f1",
    "name_f1",
    "dose_accuracy",
    "frequency_accuracy",
    "exact_match_rate",
    "errors_missed",
    "errors_spurious",
    "errors_wrong_dose",
    "errors_wrong_frequency",
    "parse_errors",
    "api_errors",
)
# Differences that make two runs' metrics not directly comparable.
COMPARABLE_PARAMS = ("dataset_sha256", "split", "n_examples")


def _tracking_uri() -> str:
    return os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")


def _tracking_server_error(uri: str) -> str | None:
    """Say why an HTTP tracking server is unusable, without MLflow's minutes of retries."""
    if not uri.startswith(("http://", "https://")):
        return None
    try:
        with urllib.request.urlopen(f"{uri.rstrip('/')}/health", timeout=5):
            return None
    except (OSError, ValueError) as exc:
        return f"MLflow tracking server {uri} is not reachable ({exc}). Start it, or set MLFLOW_TRACKING_URI."


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def cmd_eval(args: argparse.Namespace) -> int:
    if args.split == "test" and not args.final:
        print("The test split is for the final evaluation; pass --final to use it.", file=sys.stderr)
        return 2
    if args.final and args.split != "test":
        print("--final is only for the test split.", file=sys.stderr)
        return 2
    if args.extractor == "baseline":
        extractor = BaselineExtractor()
    else:
        try:
            extractor = LLMExtractor(args.model, args.prompt)
        except RuntimeError as exc:  # no Azure endpoint or key in the environment
            print(exc, file=sys.stderr)
            return 2
    examples = load_examples(args.split)[: args.limit]
    if error := _tracking_server_error(_tracking_uri()):
        print(error, file=sys.stderr)
        return 2
    mlflow.set_tracking_uri(_tracking_uri())
    result = run_eval(
        examples,
        extractor,
        split=args.split,
        experiment=args.experiment,
        run_name=args.run_name,
        final=args.final,
    )
    print(f"run_id={result.run_id}")
    for key in HEADLINE:
        print(f"{key}={result.metrics[key]:.3f}")
    failures = [r for r in result.rows if not r["exact"]]
    if failures:
        print(f"\n{len(failures)} of {len(result.rows)} examples not exact:")
        for row in failures:
            kinds = ", ".join(sorted({e["type"] for e in row["errors"]}))
            print(f"  {row['id']}: {kinds}")
    if result.metrics["api_errors"] == len(result.rows):
        print(
            "\nEvery note failed with an API error; the run is tagged complete=false.",
            file=sys.stderr,
        )
        return 1
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    if error := _tracking_server_error(_tracking_uri()):
        print(error, file=sys.stderr)
        return 2
    mlflow.set_tracking_uri(_tracking_uri())
    client = mlflow.MlflowClient()
    try:
        a, b = client.get_run(args.run_a), client.get_run(args.run_b)
    except mlflow.exceptions.MlflowException as exc:
        print(f"Cannot read the runs {args.run_a}, {args.run_b}: {exc}", file=sys.stderr)
        return 2
    for param in COMPARABLE_PARAMS:
        pa, pb = a.data.params.get(param), b.data.params.get(param)
        if pa != pb:
            print(f"warning: the runs differ in {param}: {pa} vs {pb}", file=sys.stderr)
    for label, run in (("A", a), ("B", b)):
        if run.data.tags.get("complete") == "false":
            print(
                f"warning: run {label} stopped partway or every note failed (complete=false)",
                file=sys.stderr,
            )
    pa, pb = (r.data.params.get("prompt_sha256") for r in (a, b))
    same_version = a.data.params.get("prompt_version") == b.data.params.get("prompt_version")
    if pa and pb and pa != pb and same_version:
        print(
            f"warning: prompt {a.data.params['prompt_version']} differs between the runs "
            f"(prompt_sha256 {pa} vs {pb}); was it edited in place?",
            file=sys.stderr,
        )
    print(f"{'metric':24} {'A':>8} {'B':>8} {'B-A':>8}")
    for key in HEADLINE:
        va, vb = a.data.metrics.get(key, float("nan")), b.data.metrics.get(key, float("nan"))
        print(f"{key:24} {va:8.3f} {vb:8.3f} {vb - va:+8.3f}")
    rows_a, rows_b = load_predictions(args.run_a), load_predictions(args.run_b)
    if only := sorted(rows_a.keys() ^ rows_b.keys()):
        print(f"warning: {len(only)} examples are only in one run: {', '.join(only)}", file=sys.stderr)
    changed = [i for i in rows_a if i in rows_b and rows_a[i]["exact"] != rows_b[i]["exact"]]
    if changed:
        print("\nexamples that changed:")
        for i in changed:
            status = "fixed" if rows_b[i]["exact"] else "broke"
            print(f"  {i}: {status}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="code-setup", description="Medication-extraction eval demo")
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("eval", help="run an extractor on the eval set and log to MLflow")
    p_eval.add_argument("--extractor", choices=["baseline", "llm"], default="llm")
    p_eval.add_argument("--model", default="gpt-6.2-sol")
    p_eval.add_argument("--prompt", choices=sorted(PROMPTS), default=DEFAULT_PROMPT)
    p_eval.add_argument("--split", choices=["dev", "test"], default="dev")
    p_eval.add_argument("--final", action="store_true", help="allow the test split")
    p_eval.add_argument("--limit", type=_positive_int, help="evaluate only the first N examples")
    p_eval.add_argument("--experiment", default=DEFAULT_EXPERIMENT)
    p_eval.add_argument("--run-name")
    p_eval.set_defaults(func=cmd_eval)

    p_cmp = sub.add_parser("compare", help="compare two runs' metrics and per-example results")
    p_cmp.add_argument("run_a")
    p_cmp.add_argument("run_b")
    p_cmp.set_defaults(func=cmd_compare)

    args = parser.parse_args(argv)
    return args.func(args)
