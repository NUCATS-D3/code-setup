"""Extractors turn a note into a list of medications.

``BaselineExtractor`` is a deterministic, offline rule-based extractor: tests and
CI use it, and it gives the LLM something to beat. ``LLMExtractor`` calls a chat
model through an OpenAI-compatible endpoint (Azure AI Foundry's ``/openai/v1``).
"""

import hashlib
import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

import openai

from .dataset import Medication
from .normalize import DOSE_PATTERN, find_frequency


@dataclass
class Extraction:
    medications: list[Medication]
    raw: str = ""
    error: str | None = None
    error_type: str = "parse_error"
    latency_s: float = 0.0
    usage: dict[str, int] = field(default_factory=dict)
    # The API error says nothing about this note: the endpoint is unreachable,
    # failing or rate limited. Several in a row stop the run.
    endpoint_failure: bool = False


class Extractor(Protocol):
    name: str

    def params(self) -> dict[str, str]: ...

    def extract(self, text: str) -> Extraction: ...


# Generic names the baseline can recognize. It knows nothing about brand names,
# negation, discontinued drugs, or whose medication it is.
LEXICON = (
    "acetaminophen",
    "albuterol",
    "amlodipine",
    "apixaban",
    "aspirin",
    "atorvastatin",
    "cetirizine",
    "cholecalciferol",
    "folic acid",
    "gabapentin",
    "hydrochlorothiazide",
    "ibuprofen",
    "insulin",
    "insulin glargine",
    "levothyroxine",
    "lisinopril",
    "losartan",
    "metformin",
    "methotrexate",
    "metoprolol",
    "metoprolol succinate",
    "omeprazole",
    "prednisone",
    "rosuvastatin",
    "sertraline",
    "simvastatin",
    "sitagliptin",
    "warfarin",
)
# Longest first, so "insulin glargine" wins over "insulin".
_DRUG_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(d) for d in sorted(LEXICON, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


class BaselineExtractor:
    name = "baseline"

    def params(self) -> dict[str, str]:
        return {"extractor": self.name, "lexicon_size": str(len(LEXICON))}

    def extract(self, text: str) -> Extraction:
        start = time.perf_counter()
        mentions = list(_DRUG_PATTERN.finditer(text))
        medications = []
        for i, mention in enumerate(mentions):
            end = mentions[i + 1].start() if i + 1 < len(mentions) else len(text)
            window = text[mention.end() : end]
            dose = DOSE_PATTERN.search(window)
            medications.append(
                Medication(
                    name=mention.group(1).lower(),
                    dose=dose.group(0) if dose else None,
                    frequency=find_frequency(window),
                )
            )
        return Extraction(medications, latency_s=time.perf_counter() - start)


PROMPTS = {
    "v1": (
        "Extract the medications from the clinical note.\n"
        'Return JSON: {"medications": [{"name": str, "dose": str | null, '
        '"frequency": str | null}]}. Use null when a value is not stated.'
    ),
    # v2: states the labelling rules that run llm-v1's errors showed were missing.
    "v2": (
        "Extract the patient's current medications from the clinical note.\n"
        "Rules:\n"
        "- Include only medications the patient is taking now. Skip medications that "
        "were stopped or discontinued, allergies, and medications taken by anyone "
        "else, such as family members.\n"
        "- When a dose changes, report only the current dose.\n"
        "- name: the generic ingredient name in lowercase (a brand name such as "
        "Coumadin becomes warfarin). Do not include device or formulation words "
        "such as inhaler, tablet, or patch.\n"
        "- dose and frequency: copy them as written in the note, or null when not stated.\n"
        'Return JSON: {"medications": [{"name": str, "dose": str | null, '
        '"frequency": str | null}]}. Return {"medications": []} when there are none.'
    ),
}
DEFAULT_PROMPT = "v2"


class ParseError(ValueError):
    pass


class UnusableReply(Exception):
    """The API answered, but the reply can't be scored: filtered or cut off."""

    def __init__(self, message: str, error_type: str, usage: dict[str, int], raw: str):
        super().__init__(message)
        self.error_type = error_type
        self.usage = usage
        self.raw = raw  # kept in predictions.json, so you can see what came back


def parse_response(raw: str) -> list[Medication]:
    """Parse the model's JSON reply into medications.

    One malformed item makes the whole reply a parse error, so the note is scored
    as failed rather than partly right. Numbers are accepted for dose and frequency;
    objects and lists are not.
    """
    text = raw.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError(f"not JSON: {exc}") from exc
    items = data.get("medications") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ParseError("expected a 'medications' list")
    medications = []
    for item in items:
        name = item.get("name") if isinstance(item, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ParseError(f"medication without a name: {item!r}")
        dose, frequency = item.get("dose"), item.get("frequency")
        for field_name, value in (("dose", dose), ("frequency", frequency)):
            # bool is an int in Python, but true/false is not a dose or frequency.
            if isinstance(value, (bool, dict, list)):
                raise ParseError(f"{field_name} must be text or null: {item!r}")
        medications.append(
            Medication(
                name=item["name"],
                dose=None if dose is None else str(dose),
                frequency=None if frequency is None else str(frequency),
            )
        )
    return medications


Complete = Callable[[list[dict]], tuple[str, dict[str, int]]]

# Failures that hit one note (a content-filter rejection, a timeout or dropped
# connection, rate limiting that outlasts the client's retries) are recorded and
# the run goes on; run_eval stops after several endpoint failures in a row.
# Anything else, such as a bad key or an unknown deployment, would fail every
# note, so it stops the run before more calls are made.
PER_NOTE_API_ERRORS = (
    openai.BadRequestError,
    openai.RateLimitError,
    openai.APIConnectionError,  # includes APITimeoutError
    openai.InternalServerError,
)
ENDPOINT_ERRORS = (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError)


def openai_complete(model: str) -> Complete:
    """Build a completion function for the Azure OpenAI v1 endpoint in the environment."""
    base_url = os.environ.get("AZURE_OPENAI_BASE_URL") or os.environ.get("AZURE_OPENAI_ENDPOINT")
    api_key = os.environ.get("AZURE_OPENAI_API_KEY")
    if not base_url or not api_key:
        raise RuntimeError(
            "Set AZURE_OPENAI_BASE_URL and AZURE_OPENAI_API_KEY (for example in .envrc)."
        )
    # The model version each reply reports, so a run records what actually answered.
    versions: set[str] = set()
    client = openai.OpenAI(base_url=base_url, api_key=api_key, timeout=120.0, max_retries=3)

    def complete(messages: list[dict]) -> tuple[str, dict[str, int]]:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            response_format={"type": "json_object"},
        )
        usage = {}
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
            }
        if reported := getattr(response, "model", None):
            fingerprint = getattr(response, "system_fingerprint", None)
            versions.add(f"{reported} ({fingerprint})" if fingerprint else reported)
        choice = response.choices[0]
        content = choice.message.content or ""
        # A filtered or cut-off reply may hold a partial list, so it is never scored.
        if choice.finish_reason == "content_filter":
            raise UnusableReply("content_filter: Azure blocked the reply", "api_error", usage, content)
        if choice.finish_reason == "length":
            raise UnusableReply("reply truncated at the length limit", "parse_error", usage, content)
        return content, usage

    complete.model_versions = versions
    return complete


class LLMExtractor:
    name = "llm"

    def __init__(self, model: str, prompt_version: str = DEFAULT_PROMPT, complete: Complete | None = None):
        if prompt_version not in PROMPTS:
            raise ValueError(f"unknown prompt {prompt_version!r}; have {sorted(PROMPTS)}")
        self.model = model
        self.prompt_version = prompt_version
        self.complete = complete or openai_complete(model)

    @property
    def prompt(self) -> str:
        return PROMPTS[self.prompt_version]

    def params(self) -> dict[str, str]:
        return {
            "extractor": self.name,
            "model": self.model,
            "prompt_version": self.prompt_version,
            # Catches a prompt edited in place, which would keep its version name.
            "prompt_sha256": hashlib.sha256(self.prompt.encode()).hexdigest()[:12],
            # Neither is sent, so the deployment's defaults apply.
            "temperature": "api-default",
            "seed": "none",
        }

    @property
    def model_versions(self) -> set[str]:
        """Model versions the API reported so far (empty for a fake ``complete``)."""
        return set(getattr(self.complete, "model_versions", ()))

    def reset_model_versions(self) -> None:
        """Forget earlier replies' versions, so a run tags only what answered it."""
        getattr(self.complete, "model_versions", set()).clear()

    def extract(self, text: str) -> Extraction:
        messages = [
            {"role": "system", "content": self.prompt},
            {"role": "user", "content": text},
        ]
        start = time.perf_counter()
        try:
            raw, usage = self.complete(messages)
        except PER_NOTE_API_ERRORS as exc:
            error = f"{type(exc).__name__}: {exc}"
            return Extraction(
                [],
                error=error,
                error_type="api_error",
                latency_s=time.perf_counter() - start,
                endpoint_failure=isinstance(exc, ENDPOINT_ERRORS),
            )
        except UnusableReply as exc:
            return Extraction(
                [],
                raw=exc.raw,
                error=str(exc),
                error_type=exc.error_type,
                latency_s=time.perf_counter() - start,
                usage=exc.usage,
            )
        latency = time.perf_counter() - start
        try:
            medications, error = parse_response(raw), None
        except ParseError as exc:
            medications, error = [], str(exc)
        return Extraction(medications, raw=raw, error=error, latency_s=latency, usage=usage)
