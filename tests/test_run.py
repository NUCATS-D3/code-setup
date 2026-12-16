import hashlib
import socket
import subprocess
import time
from pathlib import Path

import mlflow
import openai
import pytest

from code_setup.medeval.cli import main
from code_setup.medeval.dataset import load_examples
from code_setup.medeval.extractors import PROMPTS, BaselineExtractor, LLMExtractor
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
    assert result.rows[1]["errors"][0]["type"] == "api_error"
    assert not result.rows[1]["exact"]
    assert (result.metrics["api_errors"], result.metrics["parse_errors"]) == (1.0, 0.0)


def test_dropped_connection_on_one_note_is_logged_and_the_run_continues(tracking_uri, api_error):
    examples = load_examples("dev")[:3]

    def complete(messages):
        if messages[1]["content"] == examples[1].text:
            raise api_error(openai.APIConnectionError)
        return '{"medications": []}', {}

    result = run_eval(examples, LLMExtractor("fake-model", complete=complete), split="dev")
    assert len(result.rows) == 3
    assert result.rows[1]["errors"][0]["type"] == "api_error"
    assert result.metrics["api_errors"] == 1.0


def _runs(experiment):
    client = mlflow.MlflowClient()
    exp = client.get_experiment_by_name(experiment)
    return [] if exp is None else client.search_runs([exp.experiment_id])


def _all_runs():
    client = mlflow.MlflowClient()
    ids = [e.experiment_id for e in client.search_experiments()]
    return client.search_runs(ids) if ids else []


def test_a_completed_run_is_tagged_complete(tracking_uri):
    result = run_eval(load_examples("dev")[:2], BaselineExtractor(), split="dev")
    assert mlflow.MlflowClient().get_run(result.run_id).data.tags["complete"] == "true"


@pytest.mark.parametrize("failure", [RuntimeError("boom"), KeyboardInterrupt()])
def test_a_run_that_fails_partway_keeps_the_finished_notes(tracking_uri, failure):
    examples = load_examples("dev")[:5]
    calls = []

    def complete(messages):
        calls.append(messages)
        if len(calls) == 3:
            raise failure
        return '{"medications": []}', {"prompt_tokens": 10, "completion_tokens": 2}

    with pytest.raises(type(failure)):
        run_eval(examples, LLMExtractor("fake-model", complete=complete), split="dev", experiment="partial")
    assert len(calls) == 3  # stopped at the failing note

    [run] = _runs("partial")
    # The issue asks for FAILED on any exception, Ctrl-C included (MLflow also has KILLED).
    assert run.info.status == "FAILED"
    assert run.data.tags["complete"] == "false"
    predictions = load_predictions(run.info.run_id)
    assert list(predictions) == [e.id for e in examples[:2]]


def test_a_broken_endpoint_stops_the_run_after_a_few_notes(tracking_uri, api_error):
    examples = load_examples("dev")[:6]
    calls = []

    def complete(messages):
        calls.append(messages)
        raise api_error(openai.APIConnectionError)

    with pytest.raises(RuntimeError, match="in a row"):
        run_eval(examples, LLMExtractor("fake-model", complete=complete), split="dev", experiment="down")
    assert len(calls) == 3
    [run] = _runs("down")
    assert (run.info.status, run.data.tags["complete"]) == ("FAILED", "false")


def test_content_filter_rejections_in_a_row_do_not_stop_the_run(tracking_uri, api_error):
    def complete(messages):
        raise api_error(openai.BadRequestError)

    result = run_eval(load_examples("dev")[:4], LLMExtractor("m", complete=complete), split="dev")
    assert result.metrics["api_errors"] == 4


def test_a_logging_failure_does_not_hide_why_the_run_stopped(tracking_uri, monkeypatch):
    def complete(messages):
        raise KeyError("the real problem")

    def broken_log_dict(*args, **kwargs):
        raise OSError("artifact store is down")

    monkeypatch.setattr(mlflow, "log_dict", broken_log_dict)
    with pytest.raises(KeyError, match="the real problem"):
        run_eval(load_examples("dev")[:2], LLMExtractor("fake-model", complete=complete), split="dev")


def test_compare_warns_about_a_run_that_stopped_partway(tracking_uri, capsys):
    def complete(messages):
        raise RuntimeError("stop")

    full = run_eval(load_examples("dev")[:1], BaselineExtractor(), split="dev", experiment="cmp")
    with pytest.raises(RuntimeError):
        run_eval(load_examples("dev")[:1], LLMExtractor("m", complete=complete), split="dev", experiment="cmp")
    [partial] = [r for r in _runs("cmp") if r.info.run_id != full.run_id]
    capsys.readouterr()
    assert main(["compare", full.run_id, partial.info.run_id]) == 0
    assert "run B stopped partway" in capsys.readouterr().err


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


def _recording_extractor():
    calls = []
    extractor = LLMExtractor("fake-model", complete=lambda m: calls.append(m) or ('{"medications": []}', {}))
    return extractor, calls


def test_run_eval_rejects_test_examples_labelled_as_dev(tracking_uri):
    extractor, calls = _recording_extractor()
    with pytest.raises(ValueError, match="split"):
        run_eval(load_examples("test"), extractor, split="dev")
    assert calls == []
    assert _all_runs() == []


def test_run_eval_rejects_examples_from_mixed_splits(tracking_uri):
    extractor, calls = _recording_extractor()
    with pytest.raises(ValueError, match="split"):
        run_eval(load_examples(), extractor, split="dev")
    assert calls == []
    assert _all_runs() == []


def test_run_eval_rejects_final_on_the_dev_split(tracking_uri):
    extractor, calls = _recording_extractor()
    with pytest.raises(ValueError, match="final"):
        run_eval(load_examples("dev"), extractor, split="dev", final=True)
    assert calls == []
    assert _all_runs() == []


def test_cli_refuses_final_on_the_dev_split(tracking_uri, capsys):
    assert main(["eval", "--extractor", "baseline", "--split", "dev", "--final"]) == 2
    assert "--final" in capsys.readouterr().err
    assert _all_runs() == []


def test_run_eval_logs_the_prompt_hash(tracking_uri):
    extractor, _ = _recording_extractor()
    result = run_eval(load_examples("dev")[:1], extractor, split="dev")
    params = mlflow.MlflowClient().get_run(result.run_id).data.params
    assert params["prompt_sha256"] == hashlib.sha256(extractor.prompt.encode("utf-8")).hexdigest()[:12]


def test_compare_warns_when_a_prompt_was_edited_in_place(tracking_uri, capsys, monkeypatch):
    # Same prompt_version, different text: exactly the edit prompt_version can't show.
    extractor, _ = _recording_extractor()
    run_a = run_eval(load_examples("dev")[:2], extractor, split="dev").run_id
    monkeypatch.setitem(PROMPTS, extractor.prompt_version, extractor.prompt + "\nEdited in place.")
    run_b = run_eval(load_examples("dev")[:2], extractor, split="dev").run_id
    capsys.readouterr()

    assert main(["compare", run_a, run_b]) == 0
    assert "prompt_sha256" in capsys.readouterr().err


def test_compare_does_not_warn_about_the_prompt_when_it_is_unchanged(tracking_uri, capsys):
    extractor, _ = _recording_extractor()
    run_a = run_eval(load_examples("dev")[:2], extractor, split="dev").run_id
    run_b = run_eval(load_examples("dev")[:2], extractor, split="dev").run_id
    capsys.readouterr()

    assert main(["compare", run_a, run_b]) == 0
    assert "prompt" not in capsys.readouterr().err


class _VersionedExtractor(BaselineExtractor):
    """An extractor that reports the model versions the API used."""

    model_versions = frozenset({"gpt-6.2-sol-2026-11-01 (fp_b)", "gpt-6.2-sol-2026-11-01 (fp_a)"})


def test_run_eval_tags_the_model_versions_the_api_reported(tracking_uri):
    result = run_eval(load_examples("dev")[:1], _VersionedExtractor(), split="dev")
    tags = mlflow.MlflowClient().get_run(result.run_id).data.tags
    assert tags["model.version"] == "gpt-6.2-sol-2026-11-01 (fp_a), gpt-6.2-sol-2026-11-01 (fp_b)"


def test_run_eval_tags_versions_seen_during_the_run(tracking_uri, monkeypatch):
    # End to end: openai_complete learns the version from the responses of this run.
    from types import SimpleNamespace

    from code_setup.medeval.extractors import openai_complete

    monkeypatch.setenv("AZURE_OPENAI_BASE_URL", "http://127.0.0.1:9/openai/v1")  # closed port
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "fake-key")

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            choice = SimpleNamespace(
                message=SimpleNamespace(content='{"medications": []}'), finish_reason="stop"
            )
            return SimpleNamespace(
                choices=[choice], usage=None, model="gpt-6.2-sol-2026-11-01", system_fingerprint="fp_abc"
            )

    monkeypatch.setattr(openai, "OpenAI", FakeClient)
    extractor = LLMExtractor("fake-model", complete=openai_complete("fake-model"))
    result = run_eval(load_examples("dev")[:2], extractor, split="dev")
    tags = mlflow.MlflowClient().get_run(result.run_id).data.tags
    assert tags["model.version"] == "gpt-6.2-sol-2026-11-01 (fp_abc)"


def _fake_versioned_client(monkeypatch, fingerprints, fail_after=None):
    """openai.OpenAI stand-in whose replies report the given fingerprints in turn."""
    from types import SimpleNamespace

    monkeypatch.setenv("AZURE_OPENAI_BASE_URL", "http://127.0.0.1:9/openai/v1")  # closed port
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "fake-key")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            calls.append(kwargs)
            if fail_after is not None and len(calls) > fail_after:
                raise RuntimeError("extractor broke")
            choice = SimpleNamespace(
                message=SimpleNamespace(content='{"medications": []}'), finish_reason="stop"
            )
            return SimpleNamespace(
                choices=[choice], usage=None, model="m", system_fingerprint=fingerprints[len(calls) - 1]
            )

    monkeypatch.setattr(openai, "OpenAI", FakeClient)


def test_a_reused_extractor_tags_only_the_versions_of_each_run(tracking_uri, monkeypatch):
    from code_setup.medeval.extractors import openai_complete

    _fake_versioned_client(monkeypatch, ["fp_1", "fp_2"])
    extractor = LLMExtractor("fake-model", complete=openai_complete("fake-model"))
    first = run_eval(load_examples("dev")[:1], extractor, split="dev")
    second = run_eval(load_examples("dev")[1:2], extractor, split="dev")
    client = mlflow.MlflowClient()
    assert client.get_run(first.run_id).data.tags["model.version"] == "m (fp_1)"
    assert client.get_run(second.run_id).data.tags["model.version"] == "m (fp_2)"


def test_a_run_that_fails_partway_still_tags_the_model_version(tracking_uri, monkeypatch):
    from code_setup.medeval.extractors import openai_complete

    _fake_versioned_client(monkeypatch, ["fp_1"], fail_after=1)
    extractor = LLMExtractor("fake-model", complete=openai_complete("fake-model"))
    with pytest.raises(RuntimeError, match="extractor broke"):
        run_eval(load_examples("dev")[:3], extractor, split="dev", experiment="partial-version")
    [run] = _runs("partial-version")
    assert run.info.status == "FAILED"
    assert run.data.tags["model.version"] == "m (fp_1)"


def test_run_eval_sets_no_model_version_tag_without_versions(tracking_uri):
    result = run_eval(load_examples("dev")[:1], BaselineExtractor(), split="dev")
    assert "model.version" not in mlflow.MlflowClient().get_run(result.run_id).data.tags


def test_run_eval_logs_temperature_and_seed_for_the_llm_extractor(tracking_uri):
    extractor, _ = _recording_extractor()
    result = run_eval(load_examples("dev")[:1], extractor, split="dev")
    params = mlflow.MlflowClient().get_run(result.run_id).data.params
    assert (params["temperature"], params["seed"]) == ("api-default", "none")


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


def _cli_llm_with(monkeypatch, complete):
    """Make `eval --extractor llm` use a fake completion function instead of the model."""
    from code_setup.medeval import cli

    def build(model, prompt_version, *args, **kwargs):
        return LLMExtractor(model, prompt_version, complete=complete)

    monkeypatch.setattr(cli, "LLMExtractor", build)


def test_a_run_where_every_note_failed_with_an_api_error_is_not_complete(
    tracking_uri, monkeypatch, capsys, api_error
):
    # Per-note errors (content filter) never trigger the in-a-row stop, so the run
    # reaches the end with nothing extracted. It must not look like a finished run.
    def complete(messages):
        raise api_error(openai.BadRequestError)

    _cli_llm_with(monkeypatch, complete)
    code = main(["eval", "--extractor", "llm", "--limit", "3"])
    err = capsys.readouterr().err
    [run] = _all_runs()
    assert run.data.metrics["api_errors"] == 3.0
    assert run.data.tags["complete"] == "false"
    assert code != 0
    assert "Every note failed with an API error" in err


def test_a_run_with_some_api_errors_is_still_complete(tracking_uri, monkeypatch, capsys, api_error):
    examples = load_examples("dev")[:3]

    def complete(messages):
        if messages[1]["content"] == examples[0].text:
            raise api_error(openai.BadRequestError)
        return '{"medications": []}', {}

    _cli_llm_with(monkeypatch, complete)
    assert main(["eval", "--extractor", "llm", "--limit", "3"]) == 0
    [run] = _all_runs()
    assert run.data.tags["complete"] == "true"
    assert run.data.metrics["api_errors"] == 1.0


def test_git_tags_come_from_the_repository_not_the_current_directory(tracking_uri):
    # tracking_uri has changed into tmp_path, which is not inside a git repository.
    repo = Path(__file__).parent
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    outside = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True, check=False)
    assert outside.returncode != 0, "tmp_path should not be inside a git repository"

    result = run_eval(load_examples("dev")[:1], BaselineExtractor(), split="dev")
    tags = mlflow.MlflowClient().get_run(result.run_id).data.tags
    assert tags.get("git.commit") == head
    assert tags.get("git.dirty") in ("true", "false")


def test_cli_eval_without_azure_settings_exits_cleanly(tracking_uri, monkeypatch, capsys):
    for name in ("AZURE_OPENAI_BASE_URL", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert main(["eval", "--extractor", "llm"]) == 2
    err = capsys.readouterr().err
    assert "AZURE_OPENAI" in err
    assert "Traceback" not in err
    assert _all_runs() == []


def test_compare_with_an_unknown_run_id_exits_cleanly(tracking_uri, capsys):
    assert main(["compare", "nope", "nope2"]) == 2
    err = capsys.readouterr().err
    assert "nope" in err
    assert "Traceback" not in err


def test_compare_stops_quickly_when_the_tracking_server_is_down(tracking_uri, monkeypatch, capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # closed again once the block exits
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"http://127.0.0.1:{port}")
    # Only so the current code fails in seconds instead of retrying for minutes;
    # the fix is expected to check /health first, as eval does.
    monkeypatch.setenv("MLFLOW_HTTP_REQUEST_MAX_RETRIES", "0")
    monkeypatch.setenv("MLFLOW_HTTP_REQUEST_TIMEOUT", "5")
    start = time.monotonic()
    assert main(["compare", "run-a", "run-b"]) == 2
    assert time.monotonic() - start < 15
    assert "not reachable" in capsys.readouterr().err
