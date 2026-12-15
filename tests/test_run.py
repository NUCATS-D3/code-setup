import mlflow

from code_setup.medeval.cli import main
from code_setup.medeval.dataset import load_examples
from code_setup.medeval.extractors import BaselineExtractor, LLMExtractor
from code_setup.medeval.run import load_predictions, run_eval


def test_run_eval_logs_params_metrics_and_predictions(tracking_uri):
    examples = load_examples("dev")
    result = run_eval(examples, BaselineExtractor(), split="dev", experiment="test-exp")

    run = mlflow.MlflowClient().get_run(result.run_id)
    assert run.data.params["extractor"] == "baseline"
    assert run.data.params["split"] == "dev"
    assert run.data.params["n_examples"] == str(len(examples))
    assert run.data.tags["dataset.synthetic"] == "true"
    assert run.data.metrics["strict_f1"] == result.metrics["strict_f1"]

    predictions = load_predictions(result.run_id)
    assert set(predictions) == {e.id for e in examples}
    errors = mlflow.artifacts.load_dict(f"runs:/{result.run_id}/errors.json")["errors"]
    assert len(errors) == sum(len(r["errors"]) for r in result.rows)


def test_baseline_misses_what_a_lexicon_cannot_know(tracking_uri):
    # The baseline has no brand names, negation, or "whose drug is it" logic.
    # These known failures are what the LLM extractor has to beat.
    result = run_eval(load_examples("dev"), BaselineExtractor(), split="dev", experiment="test-exp")
    failed = {r["id"] for r in result.rows if not r["exact"]}
    assert {"d05", "d08", "d15"} <= failed
    assert 0 < result.metrics["strict_f1"] < 1


def test_refusal_on_a_note_without_medications_is_not_exact(tracking_uri):
    [d04] = [e for e in load_examples("dev") if e.id == "d04"]
    assert d04.medications == ()
    refuse = LLMExtractor("fake-model", complete=lambda messages: ("Sorry, I can't help.", {}))
    result = run_eval([d04], refuse, split="dev", experiment="test-exp")
    assert not result.rows[0]["exact"]
    assert result.metrics["exact_match_rate"] == 0.0
    assert result.metrics["parse_errors"] == 1.0


def test_cli_eval_and_compare(tracking_uri, capsys):
    assert main(["eval", "--extractor", "baseline", "--limit", "3"]) == 0
    first = capsys.readouterr().out
    assert main(["eval", "--extractor", "baseline"]) == 0
    second = capsys.readouterr().out
    run_a = first.splitlines()[0].removeprefix("run_id=")
    run_b = second.splitlines()[0].removeprefix("run_id=")

    assert main(["compare", run_a, run_b]) == 0
    assert "strict_f1" in capsys.readouterr().out


def test_cli_refuses_test_split_without_final(tracking_uri, capsys):
    assert main(["eval", "--extractor", "baseline", "--split", "test"]) == 2
    assert "--final" in capsys.readouterr().err
