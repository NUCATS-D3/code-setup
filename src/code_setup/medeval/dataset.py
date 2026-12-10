"""The synthetic medication-extraction evaluation set.

Every note is invented for this demo; none comes from a real patient.
"""

import hashlib
import json
from dataclasses import dataclass
from importlib import resources

DATASET_NAME = "medications"
DATASET_VERSION = "v1"
SPLITS = ("dev", "test")


@dataclass(frozen=True)
class Medication:
    name: str
    dose: str | None = None
    frequency: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "Medication":
        return cls(data["name"], data.get("dose"), data.get("frequency"))

    def to_dict(self) -> dict:
        return {"name": self.name, "dose": self.dose, "frequency": self.frequency}


@dataclass(frozen=True)
class Example:
    id: str
    split: str
    text: str
    medications: tuple[Medication, ...]


def _raw_bytes() -> bytes:
    path = resources.files(__package__) / "data" / f"{DATASET_NAME}_{DATASET_VERSION}.jsonl"
    return path.read_bytes()


def dataset_sha256() -> str:
    return hashlib.sha256(_raw_bytes()).hexdigest()


def load_examples(split: str | None = None) -> list[Example]:
    if split is not None and split not in SPLITS:
        raise ValueError(f"unknown split {split!r}; expected one of {SPLITS}")
    examples = []
    for line in _raw_bytes().decode().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        example = Example(
            id=row["id"],
            split=row["split"],
            text=row["text"],
            medications=tuple(Medication.from_dict(m) for m in row["medications"]),
        )
        if split is None or example.split == split:
            examples.append(example)
    return examples
