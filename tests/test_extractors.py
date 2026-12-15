import json

import openai
import pytest

from code_setup.medeval.dataset import Medication as M
from code_setup.medeval.extractors import (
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


def test_llm_extractor_records_parse_errors_instead_of_raising():
    complete, _ = fake_complete("Sorry, I can't help with that.")
    result = LLMExtractor("fake-model", complete=complete).extract("aspirin daily")
    assert result.medications == []
    assert result.error.startswith("not JSON")
