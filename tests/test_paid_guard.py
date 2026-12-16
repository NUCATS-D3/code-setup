"""The paid llm tests must not run without MEDEVAL_RUN_PAID=1, whatever pytest options are used."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

LLM_TESTS = Path(__file__).parent / "test_llm_eval.py"

BYPASSES = [
    ["-m", "llm"],
    ["-qm", "llm"],
    ["-o", "addopts="],
    ["-c", os.devnull, "--noconftest", "-m", "llm"],
    # -p no:skipping disables the plugin that evaluates skipif marks.
    ["-p", "no:skipping", "-m", "llm"],
    ["-qp", "no:skipping", "-m", "llm"],
    ["-pno:skipping", "-m", "llm"],
    ["-p", "no:skipping", "-o", "addopts="],
]

# Signs that a paid test got as far as calling the (here: closed, local) endpoint.
CONNECTION_ATTEMPTS = ["APIConnectionError", "Connection refused", "ConnectError", "127.0.0.1:9"]


@pytest.mark.parametrize("options", BYPASSES, ids=" ".join)
def test_llm_tests_skip_without_the_opt_in_variable(options, tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "MEDEVAL_RUN_PAID"}
    # Even if the guard failed, these would only reach a closed local port.
    env |= {
        "AZURE_OPENAI_API_KEY": "fake-key-for-guard-test",
        "AZURE_OPENAI_BASE_URL": "http://127.0.0.1:9/openai/v1",
        "MLFLOW_TRACKING_URI": f"sqlite:///{tmp_path / 'mlflow.db'}",
    }
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(LLM_TESTS), "-rs", "-p", "no:cacheprovider",
         "--rootdir", str(tmp_path), *options],
        capture_output=True, text=True, env=env, cwd=tmp_path, timeout=120, check=False,
    )  # fmt: skip
    output = result.stdout + result.stderr
    summary = result.stdout.strip().splitlines()[-1]
    # No llm test ran: everything was skipped (per test or for the whole module) or
    # deselected, and nothing passed, failed or errored.
    assert "5 skipped" in summary or "5 deselected" in summary, output
    for outcome in ("passed", "failed", "error"):
        assert outcome not in summary, output
    assert result.returncode in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED), output
    for attempt in CONNECTION_ATTEMPTS:
        assert attempt not in output, output


@pytest.mark.parametrize("azure", [{}, {"AZURE_OPENAI_API_KEY": "fake-key-for-guard-test"}],
                         ids=["no settings", "key without endpoint"])  # fmt: skip
def test_llm_tests_skip_when_opted_in_without_azure_settings(azure, tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("AZURE_OPENAI_")}
    env |= azure | {
        "MEDEVAL_RUN_PAID": "1",
        "MLFLOW_TRACKING_URI": f"sqlite:///{tmp_path / 'mlflow.db'}",
    }
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(LLM_TESTS), "-rs", "-p", "no:cacheprovider",
         "--rootdir", str(tmp_path), "-o", "addopts="],
        capture_output=True, text=True, env=env, cwd=tmp_path, timeout=120, check=False,
    )  # fmt: skip
    summary = result.stdout.strip().splitlines()[-1]
    assert "5 skipped" in summary, result.stdout + result.stderr
    assert "error" not in summary, result.stdout
