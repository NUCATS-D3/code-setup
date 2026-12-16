import hashlib
import json

import openai
import pytest

from code_setup.medeval.dataset import Medication as M
from code_setup.medeval.extractors import (
    PROMPTS,
    BaselineExtractor,
    LLMExtractor,
    ParseError,
    parse_response,
)


def test_parse_plain_json():
    raw = '{"medications": [{"name": "aspirin", "dose": "81 mg", "frequency": "daily"}]}'
    assert parse_response(raw) == [M("aspirin", "81 mg", "daily")]


def test_parse_fenced_json_and_bare_list():
    raw = '```json\n[{"name": "aspirin", "dose": null}]\n```'
    assert parse_response(raw) == [M("aspirin", None, None)]


def test_parse_coerces_numeric_dose_to_text():
    assert parse_response('{"medications": [{"name": "x", "dose": 5}]}') == [M("x", "5", None)]


@pytest.mark.parametrize("raw", ["not json", '{"meds": []}', '{"medications": [{"dose": "1 mg"}]}'])
def test_parse_rejects_malformed_replies(raw):
    with pytest.raises(ParseError):
        parse_response(raw)


def test_baseline_finds_drug_dose_and_frequency():
    result = BaselineExtractor().extract("Patient takes atorvastatin 40 mg at bedtime and aspirin 81 mg daily.")
    assert result.medications == [M("atorvastatin", "40 mg", "qhs"), M("aspirin", "81 mg", "daily")]


def test_baseline_prefers_the_longest_name():
    [med] = BaselineExtractor().extract("Insulin glargine 20 units nightly.").medications
    assert med.name == "insulin glargine"


def fake_complete(reply: str):
    calls = []

    def complete(messages):
        calls.append(messages)
        return reply, {"prompt_tokens": 1, "completion_tokens": 1}

    return complete, calls


def test_llm_extractor_sends_prompt_and_note():
    complete, calls = fake_complete(json.dumps({"medications": [{"name": "aspirin"}]}))
    result = LLMExtractor("fake-model", complete=complete).extract("aspirin daily")
    assert result.medications == [M("aspirin")]
    assert result.error is None
    [messages] = calls
    assert messages[0]["role"] == "system"
    assert messages[1] == {"role": "user", "content": "aspirin daily"}


def test_parse_rejects_structured_dose_but_accepts_numbers():
    assert parse_response('[{"name": "aspirin", "dose": 81}]') == [M("aspirin", "81")]
    with pytest.raises(ParseError, match="dose"):
        parse_response('[{"name": "aspirin", "dose": {"amount": 81, "unit": "mg"}}]')


def test_llm_extractor_records_a_per_note_api_error_instead_of_raising(api_error):
    def complete(messages):
        raise api_error(openai.BadRequestError)  # e.g. Azure's content filter

    result = LLMExtractor("fake-model", complete=complete).extract("aspirin daily")
    assert result.medications == []
    assert result.error_type == "api_error"
    assert result.error.startswith("BadRequestError")


def test_llm_extractor_raises_on_errors_that_affect_every_note(api_error):
    def complete(messages):
        raise api_error(openai.AuthenticationError)

    with pytest.raises(openai.AuthenticationError):
        LLMExtractor("fake-model", complete=complete).extract("aspirin daily")


def test_llm_extractor_records_a_dropped_connection_as_a_per_note_api_error(api_error):
    # A connection that drops after the client's retries hits one note, like a timeout.
    def complete(messages):
        raise api_error(openai.APIConnectionError)

    result = LLMExtractor("fake-model", complete=complete).extract("aspirin daily")
    assert result.medications == []
    assert result.error_type == "api_error"
    assert result.error.startswith("APIConnectionError")


def test_llm_extractor_params_include_a_prompt_hash():
    complete, _ = fake_complete('{"medications": []}')
    hashes = {}
    for version in ("v1", "v2"):
        params = LLMExtractor("fake-model", version, complete=complete).params()
        expected = hashlib.sha256(PROMPTS[version].encode("utf-8")).hexdigest()[:12]
        assert params["prompt_sha256"] == expected
        hashes[version] = params["prompt_sha256"]
    assert hashes["v1"] != hashes["v2"]


# The logged hash of every prompt version. A new prompt version gets a new entry here;
# the existing entries must never change, because runs logged with a version are only
# comparable while its text stays the same. Edit a prompt in place and this test fails.
# Full sha256 of the UTF-8 prompt text; the logged param is its first 12 characters.
PROMPT_SHA256 = {
    "v1": "1901a459fcd40330e1a36a643c7acf50779e0c497ad4ce01864c0956ca8dcba9",
    "v2": "4656ab0379bb35d21f2017b4db0f552c145fc57d2abede91ad32168bc5712e37",
}


def test_prompt_hashes_are_pinned():
    assert set(PROMPT_SHA256) == set(PROMPTS)
    for version, expected in PROMPT_SHA256.items():
        assert hashlib.sha256(PROMPTS[version].encode("utf-8")).hexdigest() == expected, version


def test_logged_prompt_hash_matches_the_pinned_hash():
    complete, _ = fake_complete('{"medications": []}')
    for version, expected in PROMPT_SHA256.items():
        params = LLMExtractor("fake-model", version, complete=complete).params()
        assert params["prompt_sha256"] == expected[:12], version


def test_llm_extractor_records_parse_errors_instead_of_raising():
    complete, _ = fake_complete("Sorry, I can't help with that.")
    result = LLMExtractor("fake-model", complete=complete).extract("aspirin daily")
    assert result.medications == []
    assert result.error.startswith("not JSON")
