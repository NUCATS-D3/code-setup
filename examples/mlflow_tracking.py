# /// script
# requires-python = ">=3.10"
# dependencies = ["mlflow>=3.0,<4", "scikit-learn>=1.5,<2"]
# ///
"""Log an Iris validation run to the MLflow server selected by direnv."""

import argparse
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import mlflow
import mlflow.sklearn
import sklearn
from mlflow.models import infer_signature
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split


# git commands run here, so the tags describe this repository wherever you start the script.
HERE = Path(__file__).resolve().parent


def check_server(uri):
    """Fail fast: MLflow retries an unreachable server for minutes."""
    if not uri.startswith(("http://", "https://")):
        return
    # urllib honours HTTPS_PROXY and friends, as MLflow's own requests do.
    try:
        with urllib.request.urlopen(f"{uri.rstrip('/')}/health", timeout=5):
            pass
    except (OSError, ValueError) as error:
        sys.exit(
            f"No MLflow server at {uri} ({error}). "
            "Start one (see the MLflow chapter of the book) or set MLFLOW_TRACKING_URI."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-estimators", type=int, default=100)
    args = parser.parse_args()

    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
    check_server(tracking_uri)
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(
        os.environ.get("MLFLOW_EXPERIMENT_NAME", "agent-coding-demo")
    )

    iris = load_iris()
    seed = 42
    validation_fraction = 0.25
    x_train, x_validation, y_train, y_validation = train_test_split(
        iris.data,
        iris.target,
        test_size=validation_fraction,
        random_state=seed,
        stratify=iris.target,
    )
    model = RandomForestClassifier(n_estimators=args.n_estimators, random_state=seed)

    with mlflow.start_run(run_name=f"iris-rf-{args.n_estimators}") as run:
        mlflow.log_params(
            {
                "n_estimators": args.n_estimators,
                "random_state": seed,
                "validation_fraction": validation_fraction,
            }
        )
        mlflow.set_tags({"dataset": "sklearn-iris", "evaluation_split": "validation"})
        if issue_id := os.environ.get("BEADS_ISSUE_ID"):
            mlflow.set_tag("beads.issue", issue_id)
        try:
            revision = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL, cwd=HERE
            ).strip()
        except (FileNotFoundError, subprocess.CalledProcessError):
            revision = None
        if revision:
            mlflow.set_tag("git.commit", revision)
            # A commit alone doesn't describe uncommitted experiment changes.
            dirty = subprocess.check_output(
                ["git", "status", "--porcelain"], text=True, cwd=HERE
            ).strip()
            mlflow.set_tag("git.dirty", str(bool(dirty)).lower())

        model.fit(x_train, y_train)
        predictions = model.predict(x_validation)
        accuracy = accuracy_score(y_validation, predictions)
        mlflow.log_metric("validation_accuracy", accuracy)
        mlflow.log_dict(
            {
                "labels": iris.target_names.tolist(),
                "matrix": confusion_matrix(y_validation, predictions).tolist(),
            },
            "confusion_matrix.json",
        )
        logged_model = mlflow.sklearn.log_model(
            sk_model=model,
            name="classifier",
            # Serialize the model trained here explicitly across MLflow 3 versions.
            serialization_format=mlflow.sklearn.SERIALIZATION_FORMAT_CLOUDPICKLE,
            # Without this, MLflow records this repository's whole uv.lock as the model's
            # requirements and warns about every version it differs from.
            pip_requirements=[f"scikit-learn=={sklearn.__version__}"],
            signature=infer_signature(x_train, model.predict(x_train)),
            input_example=x_train[:2],
        )
        print(f"run_id={run.info.run_id}")
        print(f"validation_accuracy={accuracy:.4f}")
        print(f"model_uri={logged_model.model_uri}")


if __name__ == "__main__":
    main()
