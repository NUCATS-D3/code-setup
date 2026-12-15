import os

import mlflow
import pytest
from hypothesis import settings

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

# The default profile is repeatable, so the pre-push hook and CI see the same examples.
# "explore" searches randomly and much longer; use it to hunt for new failures.
settings.register_profile("default", derandomize=True, deadline=None)
settings.register_profile("explore", max_examples=5000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "default"))


@pytest.fixture
def tracking_uri(tmp_path, monkeypatch):
    """Point MLflow at a throwaway SQLite store so tests never touch a real server."""
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    monkeypatch.chdir(tmp_path)  # local artifacts land in tmp_path/mlruns
    mlflow.set_tracking_uri(uri)
    yield uri
    mlflow.set_tracking_uri(None)


@pytest.fixture
def api_error():
    """Build an OpenAI API exception without the HTTP response its __init__ needs."""

    def build(cls):
        exc = cls.__new__(cls)
        Exception.__init__(exc, "rejected")
        return exc

    return build
