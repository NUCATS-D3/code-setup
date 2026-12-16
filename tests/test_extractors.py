import hashlib
import json
from types import SimpleNamespace

import openai
import pytest

from code_setup.medeval.dataset import Medication as M
from code_setup.medeval.extractors import (
    PROMPTS,
    BaselineExtractor,
    LLMExtractor,
    ParseError,
    openai_complete,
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


@pytest.mark.parametrize(
    "raw",
    [
        '{"medications": [{"name": ""}]}',
        '{"medications": [{"name": "x", "dose": true}]}',
        '{"medications": [{"name": "x", "dose": false}]}',
        '{"medications": [{"name": "x", "frequency": true}]}',
        '{"medications": [{"name": "x", "frequency": false}]}',
    ],
)
def test_parse_rejects_an_empty_name_and_boolean_dose_or_frequency(raw):
    # A boolean is neither text nor a number; str(True) would score as the dose "True".
    with pytest.raises(ParseError):
        parse_response(raw)


def _fake_openai_client(
    monkeypatch,
    content,
    finish_reason,
    usage=None,
    model="gpt-6.2-sol-2026-11-01",
    system_fingerprint="fp_abc",
):
    """Make openai_complete talk to a fake client; nothing leaves the process.

    The response reports ``model`` and ``system_fingerprint`` like the real API.
    """
    # A closed local port and a fake key, in case anything bypasses the fake client.
    monkeypatch.setenv("AZURE_OPENAI_BASE_URL", "http://127.0.0.1:9/openai/v1")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "fake-key")
    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            calls.append(kwargs)
            choice = SimpleNamespace(
                message=SimpleNamespace(content=content), finish_reason=finish_reason
            )
            return SimpleNamespace(
                choices=[choice], usage=usage, model=model, system_fingerprint=system_fingerprint
            )

    monkeypatch.setattr(openai, "OpenAI", FakeClient)
    return calls


def test_openai_complete_with_finish_reason_stop_parses(monkeypatch):
    calls = _fake_openai_client(monkeypatch, '{"medications": [{"name": "aspirin"}]}', "stop")
    result = LLMExtractor("fake-model", complete=openai_complete("fake-model")).extract("aspirin")
    assert len(calls) == 1
    assert result.error is None
    assert result.medications == [M("aspirin")]


@pytest.mark.parametrize("content", [None, "", '{"medications": []}'])
def test_a_content_filtered_reply_is_an_api_error(monkeypatch, content):
    # Even a reply that parses must not count: the filter cut the model off.
    _fake_openai_client(monkeypatch, content, "content_filter")
    result = LLMExtractor("fake-model", complete=openai_complete("fake-model")).extract("aspirin")
    assert result.medications == []
    assert result.error_type == "api_error"
    assert "content_filter" in result.error
    assert not result.endpoint_failure  # about this note, not the endpoint


@pytest.mark.parametrize(
    "content",
    ['{"medications": [{"name": "aspirin", "dose": "81', '{"medications": [{"name": "aspirin"}]}'],
)
def test_a_reply_cut_off_at_the_length_limit_is_reported_as_truncated(monkeypatch, content):
    # The second reply happens to be valid JSON, but the model was cut off, so the
    # list may be incomplete; it must not be scored as the model's answer.
    _fake_openai_client(monkeypatch, content, "length")
    result = LLMExtractor("fake-model", complete=openai_complete("fake-model")).extract("aspirin")
    assert result.medications == []
    assert result.error is not None
    assert "truncated" in result.error
    assert result.error_type == "parse_error"


def test_an_unusable_reply_keeps_its_text_and_token_usage(monkeypatch):
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=4096)
    _fake_openai_client(monkeypatch, '{"medications": [{"name": "asp', "length", usage)
    result = LLMExtractor("fake-model", complete=openai_complete("fake-model")).extract("aspirin")
    assert result.raw == '{"medications": [{"name": "asp'
    assert result.usage == {"prompt_tokens": 100, "completion_tokens": 4096}


def test_llm_extractor_params_record_that_temperature_and_seed_are_not_sent():
    complete, _ = fake_complete('{"medications": []}')
    params = LLMExtractor("fake-model", complete=complete).params()
    assert params["temperature"] == "api-default"
    assert params["seed"] == "none"


def test_openai_complete_sends_no_temperature_or_seed(monkeypatch):
    # The params above describe what is sent; they must stay true.
    calls = _fake_openai_client(monkeypatch, '{"medications": []}', "stop")
    LLMExtractor("fake-model", complete=openai_complete("fake-model")).extract("aspirin")
    [kwargs] = calls
    assert "temperature" not in kwargs
    assert "seed" not in kwargs


def test_llm_extractor_records_the_model_version_the_api_reports(monkeypatch):
    _fake_openai_client(monkeypatch, '{"medications": []}', "stop")
    extractor = LLMExtractor("fake-model", complete=openai_complete("fake-model"))
    extractor.extract("aspirin")
    extractor.extract("metformin")
    assert extractor.model_versions == {"gpt-6.2-sol-2026-11-01 (fp_abc)"}


def test_model_version_without_a_fingerprint_is_just_the_model(monkeypatch):
    _fake_openai_client(monkeypatch, '{"medications": []}', "stop", system_fingerprint=None)
    extractor = LLMExtractor("fake-model", complete=openai_complete("fake-model"))
    extractor.extract("aspirin")
    assert extractor.model_versions == {"gpt-6.2-sol-2026-11-01"}


def test_model_versions_start_empty_before_any_call(monkeypatch):
    _fake_openai_client(monkeypatch, '{"medications": []}', "stop")
    assert LLMExtractor("fake-model", complete=openai_complete("fake-model")).model_versions == set()


def test_a_fake_complete_function_gives_no_model_versions():
    complete, _ = fake_complete('{"medications": []}')
    extractor = LLMExtractor("fake-model", complete=complete)
    extractor.extract("aspirin daily")
    assert extractor.model_versions == set()


def test_llm_extractor_records_parse_errors_instead_of_raising():
    complete, _ = fake_complete("Sorry, I can't help with that.")
    result = LLMExtractor("fake-model", complete=complete).extract("aspirin daily")
    assert result.medications == []
    assert result.error.startswith("not JSON")
