"""Exercise the paid test's assertion offline with a fake completion."""

import pytest

import test_llm_eval
from code_setup.medeval.extractors import LLMExtractor


def test_hard_case_rejects_malformed_reply_when_gold_is_empty():
    extractor = LLMExtractor("fake", complete=lambda _: ("not JSON", {}))
    with pytest.raises(AssertionError, match="parse_error"):
        test_llm_eval.test_llm_handles_known_hard_case(extractor, "d15")


def test_hard_case_accepts_valid_empty_list():
    extractor = LLMExtractor("fake", complete=lambda _: ('{"medications": []}', {}))
    test_llm_eval.test_llm_handles_known_hard_case(extractor, "d15")
