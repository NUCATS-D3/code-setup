from code_setup.medeval.dataset import SPLITS, dataset_sha256, load_examples
from code_setup.medeval.normalize import (
    normalize_dose,
    normalize_frequency,
    normalize_name,
)


def test_ids_are_unique_and_splits_known():
    examples = load_examples()
    assert len({e.id for e in examples}) == len(examples)
    assert {e.split for e in examples} == set(SPLITS)


def test_split_filter():
    assert all(e.split == "dev" for e in load_examples("dev"))
    assert len(load_examples("dev")) + len(load_examples("test")) == len(load_examples())


def test_gold_labels_are_already_canonical():
    # If this fails, either fix the label or the normalizer; scoring assumes both agree.
    for example in load_examples():
        for med in example.medications:
            assert normalize_name(med.name) == med.name, example.id
            assert normalize_dose(med.dose) == med.dose, example.id
            assert normalize_frequency(med.frequency) == med.frequency, example.id


def test_dataset_hash_is_pinned():
    # Runs are comparable only on the same data. If you change the JSONL on purpose,
    # bump DATASET_VERSION and update this hash in the same commit.
    assert dataset_sha256() == "4b846a7f78e8f8c2c8921ea77fdffc8731005cc6383ae3e22f23eb013e50aa33"
