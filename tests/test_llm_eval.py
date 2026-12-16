"""Quality gate against the real model.

Opt in with ``MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q``. It calls the Azure
endpoint in the environment, so it needs network access and an API key, costs
money, and can vary between runs. Ordinary ``uv run pytest`` deselects it.
"""

import os

import pytest

from code_setup.medeval.dataset import load_examples
from code_setup.medeval.extractors import LLMExtractor
from code_setup.medeval.run import run_eval
from code_setup.medeval.scoring import score_example

MODEL = os.environ.get("MEDEVAL_MODEL", "gpt-6.2-sol")
# Raise this as the extractor improves; never lower it to make a change pass.
MIN_STRICT_F1 = 0.9

pytestmark = pytest.mark.llm


@pytest.fixture(autouse=True, scope="module")
def _paid_opt_in():
    # pytest options (-c, -o, --noconftest, combined short flags) can all undo the
    # addopts that deselects these tests. This check lives in the test file and reads
    # a variable you set on your own command line, never in .envrc, so the paid calls
    # need a deliberate opt-in. The agent roles in .opencode/agents can't set it.
    # It is a fixture, not a skipif mark, because -p no:skipping turns marks off.
    # Module scope, and a dependency of extractor, so it runs before the client is built.
    if os.environ.get("MEDEVAL_RUN_PAID") != "1":
        pytest.skip("calls the paid model endpoint; run MEDEVAL_RUN_PAID=1 uv run pytest -m llm")
    if not os.environ.get("AZURE_OPENAI_API_KEY"):
        pytest.skip("AZURE_OPENAI_API_KEY is not set")
    if not (os.environ.get("AZURE_OPENAI_BASE_URL") or os.environ.get("AZURE_OPENAI_ENDPOINT")):
        pytest.skip("AZURE_OPENAI_BASE_URL or AZURE_OPENAI_ENDPOINT is not set")


# Dev cases that failed in an earlier run (see the worked example in book/chapters/07-verification.md).
# Each one pins down a labelling rule the prompt must convey.
KNOWN_HARD_CASES = {
    "d05": "skip discontinued medications",
    "d08": "brand name -> generic ingredient",
    "d13": "no device or formulation words in the name",
    "d15": "skip medications that belong to someone else",
}


@pytest.fixture(scope="module")
def extractor(_paid_opt_in):
    return LLMExtractor(MODEL)


@pytest.mark.parametrize("example_id", sorted(KNOWN_HARD_CASES))
def test_llm_handles_known_hard_case(extractor, example_id):
    [example] = [e for e in load_examples("dev") if e.id == example_id]
    extraction = extractor.extract(example.text)
    score = score_example(list(example.medications), extraction.medications)
    assert score.exact, f"{KNOWN_HARD_CASES[example_id]}: {score.errors}"


def test_llm_meets_quality_gate_on_dev(tracking_uri):
    result = run_eval(load_examples("dev"), LLMExtractor(MODEL), split="dev", experiment="llm-gate")
    failures = {r["id"]: r["errors"] for r in result.rows if not r["exact"]}
    assert result.metrics["parse_errors"] == 0, failures
    assert result.metrics["api_errors"] == 0, failures
    assert result.metrics["strict_f1"] >= MIN_STRICT_F1, failures
