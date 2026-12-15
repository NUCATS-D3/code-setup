import socket

import mlflow
import openai
import pytest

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


def test_api_error_on_one_note_is_logged_and_the_run_continues(tracking_uri, api_error):
    examples = load_examples("dev")[:3]

    def complete(messages):
        if messages[1]["content"] == examples[1].text:
            raise api_error(openai.APITimeoutError)
        return '{"medications": []}', {}

    result = run_eval(examples, LLMExtractor("fake-model", complete=complete), split="dev")
    assert [e["type"] for e in result.rows[1]["errors"]][:1] == ["api_error"]
    assert not result.rows[1]["exact"]
    assert (result.metrics["api_errors"], result.metrics["parse_errors"]) == (1.0, 0.0)


def test_tracking_server_is_checked_before_any_extraction(tracking_uri, monkeypatch):
    calls = []

    def unreachable(name):
        raise ConnectionError("tracking server is down")

    monkeypatch.setattr(mlflow, "set_experiment", unreachable)
    extractor = LLMExtractor("fake-model", complete=lambda m: calls.append(m) or ("{}", {}))
    with pytest.raises(ConnectionError):
        run_eval(load_examples("dev"), extractor, split="dev")
    assert calls == []


def test_run_eval_guards_the_test_split_and_tags_final_runs(tracking_uri):
    with pytest.raises(ValueError, match="final"):
        run_eval(load_examples("test"), BaselineExtractor(), split="test")
    result = run_eval(load_examples("test")[:1], BaselineExtractor(), split="test", final=True)
    assert mlflow.MlflowClient().get_run(result.run_id).data.tags["final"] == "true"


def test_run_eval_refuses_an_empty_example_list(tracking_uri):
    with pytest.raises(ValueError, match="no examples"):
        run_eval([], BaselineExtractor(), split="dev")


def test_token_usage_is_logged(tracking_uri):
    usage = {"prompt_tokens": 100, "completion_tokens": 20}
    extractor = LLMExtractor("fake-model", complete=lambda m: ('{"medications": []}', usage))
    result = run_eval(load_examples("dev")[:3], extractor, split="dev")
    assert (result.metrics["prompt_tokens"], result.metrics["completion_tokens"]) == (300.0, 60.0)


@pytest.mark.parametrize("limit", ["0", "-1"])
def test_cli_rejects_a_limit_below_one(limit, capsys):
    with pytest.raises(SystemExit):
        main(["eval", "--extractor", "baseline", "--limit", limit])
    assert "--limit" in capsys.readouterr().err


def test_compare_warns_when_runs_are_not_comparable(tracking_uri, capsys):
    assert main(["eval", "--extractor", "baseline", "--limit", "3"]) == 0
    run_a = capsys.readouterr().out.splitlines()[0].removeprefix("run_id=")
    assert main(["eval", "--extractor", "baseline"]) == 0
    run_b = capsys.readouterr().out.splitlines()[0].removeprefix("run_id=")

    assert main(["compare", run_a, run_b]) == 0
    err = capsys.readouterr().err
    assert "n_examples" in err
    assert "only in one run" in err


def test_cli_stops_quickly_when_the_tracking_server_is_down(monkeypatch, capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # closed again once the block exits
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"http://127.0.0.1:{port}")
    assert main(["eval", "--extractor", "baseline"]) == 2
    assert "not reachable" in capsys.readouterr().err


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
