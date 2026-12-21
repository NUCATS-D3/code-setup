---
title: '5. marimo notebooks'
---

**Why marimo instead of Jupyter for agent work.**

- A notebook is a **plain `.py` file**, so you get readable diffs and code review, and an
  agent can edit it like any other code.
- It is **reactive**: change a cell and every dependent cell re-runs, so there is no
  hidden state from running cells out of order.
- The same file runs as a script (`python nb.py`) or as an app (`marimo run`).

## Usage

```sh
uvx marimo edit --sandbox notebook.py   # dependencies are stored inline in the file
uv add marimo && uv run marimo edit     # or as a project dependency
uvx marimo convert old.ipynb -o new.py  # from Jupyter
```

## Skills that help

- `marimo-notebook`: write notebooks in the correct format.
- `marimo-pair`: the agent works in your **live** notebook session. It runs code in
  the same kernel you are looking at, inspects variables, and adds cells.
- `jupyter-to-marimo`, `streamlit-to-marimo`: conversions.
- `marimo-batch`: prepare a notebook for scheduled runs.

**Demo:** `examples/demo_notebook.py` holds a small synthetic table of clinic
visits with a clinic picker, and no chart yet.

```sh
uvx marimo edit --sandbox --no-token examples/demo_notebook.py
```

If the notebook opens without outputs, your marimo settings don't run cells on
startup (`auto_instantiate = false`); click **Run all**. Keep the browser tab
open: the agent joins that session, and `marimo pair list` finds nothing until a
tab is connected. Then ask the agent:
*"Use marimo-pair to add a line chart of monthly visits per clinic, coloured by
clinic, below the summary table."* The cell appears and runs in your tab; change the
clinic picker and the chart follows. `--no-token` lets the agent find the
server without a token.

Use `--no-token` only on a machine where you are the only user. On a shared
server, anyone logged in can reach `127.0.0.1`, and an open marimo server lets
them run code as you. There, keep the token and reach the notebook through an
SSH tunnel.

Since marimo 0.26 the pairing tools ship with the CLI (`marimo pair list`,
`marimo pair execute`); the skill's `execute-code.sh` still works but prints a
deprecation warning. The agent's edits are saved into the `.py` file, so run
`git checkout examples/demo_notebook.py` to reset the demo.

NUCATS-D3 members can open the demo with the marimo plugin for
[herdr](02-herdr.md#the-marimo-plugin) or [Orca](02-orca.md#optional-marimo-plugin).
Run `marimo-plugin --pair` from the directory where you launched the editor.
The plugin keeps token authentication enabled.
