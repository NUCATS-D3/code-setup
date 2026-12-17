---
title: '6. MLflow: experiment tracking'
---

**What it does.** [MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/)
records an experiment's parameters, metrics, models, and artifacts. Each run has
an ID that you can cite in a Beads issue or an agent's report. Its UI lets you
compare runs instead of copying numbers from terminal output.

**How it fits.** direnv selects the tracking server and experiment. Python code
in a script or marimo notebook logs the run. The agent can inspect results
through the MLflow Python client, and Beads holds the task and acceptance
criteria. MLflow holds the evidence from the experiment.

## Choose what to record

The Iris example uses public data. The medication demo records synthetic notes,
predictions and raw model replies in MLflow. Keep both demos separate from
clinical jobs. A Git check cannot control what a tracking client sends.

Before a clinical run, agree with the data steward on the tracking destination,
artifact store, access, retention and permitted aggregates. Review small counts,
tags, filenames and error messages. Keep records, row-level predictions and model
traces out of tutorial stores. Review a synthetic run before enabling logging.

## Start a local tracking server

Run this from the project root in its own terminal or herdr pane:

```sh
uvx --from 'mlflow>=3.0,<4' mlflow server \
  --host 127.0.0.1 --port 5000 \
  --backend-store-uri sqlite:///mlflow.db \
  --artifacts-destination ./mlartifacts
```

Open <http://127.0.0.1:5000>. SQLite stores run metadata; `mlartifacts/` stores
uploaded files and models. These local outputs are ignored by this repo.

Add these settings to your project's `.envrc`, then run `direnv allow`:

```sh
export MLFLOW_TRACKING_URI="http://127.0.0.1:5000"
export MLFLOW_EXPERIMENT_NAME="agent-coding-demo"
# Optional: tag runs with the task you are working on
export BEADS_ISSUE_ID="<issue-id>"
# Optional: hide the hint MLflow 3 prints on every run
export MLFLOW_DISABLE_AGENT_HINT=1
```

Without these, the examples still work: they fall back to
`http://127.0.0.1:5000` and the `agent-coding-demo` experiment. This repository's
own `.envrc` sets only the Azure keys, so its demos rely on those defaults.

For a team server, replace the URI with its URL and use the authentication
settings supplied by its administrator. A server using MLflow basic auth reads
`MLFLOW_TRACKING_USERNAME` and `MLFLOW_TRACKING_PASSWORD` from the environment;
load them from your secret store, as you do with model-provider keys. The local
demo server above listens on loopback and does not configure authentication.
That is fine on your laptop, but on a shared server every logged-in user can
read and change its runs. Use the team server there instead.

If the agent runs on a remote machine, `127.0.0.1` refers to **that machine**.
Run the tracking server there too, or use a team URI reachable from the server.
To view a remote loopback server on your laptop, use an SSH tunnel:

```sh
ssh -o BatchMode=yes -N -L 5000:127.0.0.1:5000 user@server
```

## Log and compare two runs

[`examples/mlflow_tracking.py`](https://github.com/NUCATS-D3/code-setup/blob/main/examples/mlflow_tracking.py) uses the public
Iris dataset to train a random forest with a fixed validation split. `uv run`
installs its inline dependencies; you do not need to set up a Python project.
With the tracking server running and the environment loaded:

```sh
uv run examples/mlflow_tracking.py --n-estimators 10
uv run examples/mlflow_tracking.py --n-estimators 100
```

Each run logs the tree count, seed, split fraction, validation accuracy, a
confusion matrix, and the fitted model with its input signature. It tags the
dataset, optional Beads issue, and git revision when available, including
whether the working tree has uncommitted changes. The script prints the run ID,
accuracy, and model URI. In the UI, open `agent-coding-demo`, select both runs,
and compare them. More trees may give the same accuracy; a run records what
happened without promising an improvement.

For your own script or marimo notebook, the core pattern is:

```python
import mlflow

mlflow.set_experiment("my-project")
with mlflow.start_run(run_name="baseline") as run:
    mlflow.log_params({"seed": 42, "learning_rate": 0.01})
    # Train and evaluate here, then log the actual measured result:
    mlflow.log_metric("validation_accuracy", validation_accuracy)
    mlflow.log_artifact("figures/validation.png")
    print(run.info.run_id)
```

In a reactive notebook, use an explicit run button or a dedicated training cell
so ordinary display changes do not launch new training runs. Close each run
with the context manager before rerunning that cell.

## Let the agent inspect evidence

The agent can use the Python client with the same `MLFLOW_TRACKING_URI`; it does
not need to scrape the UI or have a special plugin. Run this in the example's
Python environment (or in a project with `mlflow` installed):

```python
import os
from mlflow import MlflowClient

client = MlflowClient()
experiment = client.get_experiment_by_name(os.environ["MLFLOW_EXPERIMENT_NAME"])
runs = client.search_runs(
    experiment_ids=[experiment.experiment_id],
    filter_string="attributes.status = 'FINISHED'",
    order_by=["metrics.validation_accuracy DESC"],
    max_results=5,
)
for run in runs:
    print(run.info.run_id, run.data.params, run.data.metrics)
```

Give the agent a concrete task: "Compare these two run IDs, inspect their
validation metrics and confusion matrices, and cite the evidence in the Beads
issue." Record the run IDs and tracking-server URL in the issue's notes.
Compare runs only when the dataset version, split, and metric definition match.
For real datasets, log those identifiers as well as the code revision; a dirty
working tree needs a saved code snapshot to reproduce the run exactly.

Use validation data for iteration and reserve the final test split for the
agreed final evaluation. Log only artifacts approved for the tracking server;
metrics and aggregate figures often suffice when row-level data is sensitive.
Tracking a run supplies evidence, but the project's acceptance checks still
decide whether the work is correct.

**Demo:** start the local server, run the example twice, compare the runs in the
UI, then ask the agent to retrieve one run's metrics and cite its ID.
