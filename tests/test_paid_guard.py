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
]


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
        capture_output=True, text=True, env=env, cwd=tmp_path, timeout=120,
    )  # fmt: skip
    summary = result.stdout.strip().splitlines()[-1]
    assert "5 skipped" in summary or "5 deselected" in summary, result.stdout
    assert "passed" not in summary and "failed" not in summary, result.stdout
