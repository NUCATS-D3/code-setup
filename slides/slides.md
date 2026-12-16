---
title: "My agent coding setup"
author: "Will Thompson"
date: "December 2026"
chapter_bar:
  labels: true
  slides: all
footer:
  left: "NUCATS D3"
  right: "auto"
custom_css: slides.css
---

<!-- layout: title-left -->

# My agent coding setup

<div class="colloquium-title-eyebrow">Team tutorial</div>
<div class="colloquium-title-rule"></div>

<div class="colloquium-title-meta">
<p class="colloquium-title-name">Will Thompson</p>
<p>NUCATS D3 · December 2026</p>
</div>

<!-- notes: The full written version is the README in NUCATS-D3/code-setup. These slides follow it section by section. -->

---

## Agenda

<!-- columns: 22/78 -->

```toc
```

|||

| Topic | What it gives you | Time |
|---|---|---|
| direnv | Keys and settings that load per project | 5 min |
| herdr | One workspace for many agents, local or remote | 10 min |
| OpenCode | The agent: models, instructions, skills, plugins | 10 min |
| Beads | An issue tracker that agents use and that lasts | 10 min |
| marimo | Reactive notebooks stored as plain `.py` files | 5 min |
| MLflow | Traceable experiment runs and comparisons | 10 min |
| Verification | Checking agent work before you trust it | 10 min |
| Template | A new project with all of it, plus a PHI check | 10 min |

---

<!-- layout: code -->

## How the pieces fit together

```text
cd into a project ──► direnv loads that project's keys and endpoints
        │
        ▼
herdr (local, or over SSH with --remote) ──► one pane per agent
        │
        ▼
opencode ──► global AGENTS.md, skills, project AGENTS.md
        │
        ├──► bd ready / bd show / bd close   (what to work on, what was done)
        ├──► marimo notebooks                 (analysis the agent can edit)
        ├──► MLflow runs                      (traceable experiment results)
        └──► tests, acceptance suite, review  (evidence the work is correct)
```

---

<!-- layout: section-break -->
<!-- chapter: direnv -->
<!-- eyebrow: Part 1 -->

## direnv: per-project environment variables

---

## What direnv does

<!-- columns: 55/45 -->

- `cd` into a directory with a `.envrc`, and its variables are exported
- `cd` out, and they are removed
- The agent starts in your shell, so it uses **that directory's** key and endpoint
- Different projects can use different Azure resources without changing agent config

|||

```sh
# ~/.zshrc
eval "$(direnv hook zsh)"
```

```box
title: direnv allow
tone: muted
content: Required for every new or changed `.envrc`.
```

---

## Keys in files, `.envrc` names a set

<!-- columns: 50/50 -->

**`~/.config/secrets/azure/`** (mode 700)

```text
IIL/
  openai-endpoint
  openai-base-url
  openai-api-key       (600)
  anthropic-endpoint
  anthropic-api-key    (600)
AIDA/
  ...the same files
```

|||

**A project's `.envrc`**

```sh
# exports AZURE_OPENAI_API_KEY etc.,
# from the IIL set only
use azure IIL
```

`use azure` and `use secrets tokens HF_TOKEN` are short helpers in `~/.config/direnv/lib/`.

direnv loads only the **nearest** `.envrc`; `source_up` inherits from the parent.

---

<!-- size: large -->

## Rules

- **No keys in `.envrc`.** It names a key set; keys live in the secrets file
- **One place to rotate**: edit the secrets file, and every project picks it up
- Still ignore `.envrc` in git; commit an `.envrc.example`
- Agents can read files, so give them keys you can revoke easily

<!-- notes: Demo: examples/direnv-demo (fake keys only; script in its README). cd into the parent, team-default, project-a, project-b and run ../show-env.sh in each; point out names-only output, source_up inheritance in project-a, and HF_TOKEN unset in project-b. -->

---

<!-- layout: section-break -->
<!-- chapter: herdr -->
<!-- eyebrow: Part 2 -->

## herdr: a terminal workspace for agents

---

<!-- size: large -->

## What herdr does

- A persistent terminal multiplexer (like tmux), built for coding agents
- Workspaces, tabs, and panes; the **sidebar shows each agent's state**
- Sessions keep running after you close the window; reattach from anywhere

```sh
herdr                                # launch or attach to the default session
herdr --session analysis             # a separate named session
herdr integration install opencode   # agent state hook
herdr integration status             # check after every herdr update
```

---

## Plugins

| Plugin | What it gives you |
|---|---|
| `herdr-web-browser` | Browser pane; agents can screenshot it and read its console and network |
| `herdr-file-viewer` | A git-aware file viewer in a split pane |
| `vscode-herdr-cockpit` | Opens the workspace in VS Code, Cursor, or Positron to review diffs |
| `dbx` | Browse and query PostgreSQL, SQLite, and DuckDB |

---

## Remote access

Run herdr **on the server** and attach from your laptop. Agents keep running while your laptop sleeps.

```sh
herdr --remote user@server                  # one-off attach over SSH
herdr machine add user@server --label gpu-box
herdr machine status                        # check without prompting for auth
```

- Use `ControlMaster` / `ControlPersist` in `~/.ssh/config` so you aren't asked to authenticate every time
- Agents on the server need their own `.envrc` files there

<!-- notes: Demo: two opencode panes on different issues, then show the sidebar status. Detach, then attach to the remote session. -->

---

## Remote machines in the desktop app

<!-- columns: 50/50 -->

**In the app**

1. Sidebar machine menu (or **Settings**) → **Add machine**
2. Pick a host from `~/.ssh/config`, or type `user@server`
3. Click the machine's workspaces in the sidebar

|||

**If it needs a password, host key, or install**

```sh
hc machine add aida-mlflow
hc machine ls          # "connected"
hc machine login aida-mlflow
```

```box
title: Separate from terminal herdr
tone: muted
content: The app runs on herdr-core (`hc`), with its own machine list and probably its own sessions. Pick one for each server.
```

<!-- notes: The app's install: curl -fsSL https://releases.herdr.dev/app/install.sh | sh -->

---

<!-- layout: section-break -->
<!-- chapter: OpenCode -->
<!-- eyebrow: Part 3 -->

## OpenCode: the coding agent

---

## Where things live

```text
~/.config/opencode/
├── opencode.json     # providers, default model
├── AGENTS.md         # global instructions (keep it short)
└── plugins/          # e.g. herdr-agent-state.js
~/.agents/skills/     # skills shared by OpenCode, Claude Code, Codex
<project>/AGENTS.md   # project operating manual
```

---

## Keys from files, one provider per resource

```json
"azure-claude-aida": {
  "canonical": "anthropic",
  "package": "@opencode/ai/providers/anthropic",
  "settings": {
    "baseURL": "https://<aida>.services.ai.azure.com/anthropic/v1",
    "apiKey": "{file:~/.config/secrets/azure/AIDA/anthropic-api-key}"
  }
}
```

<div class="text-sm">

- OpenCode's **background service ignores your terminal's environment**: a fake key exported in the terminal still got an answer
- So providers read the **same key files** as direnv, and each resource is its own provider
- A project picks a resource by picking a model: `{"model": "azure-claude-aida/claude-opus-5-5"}` in its `opencode.json`
- After rotating a key: `touch ~/.config/opencode/opencode.json` to reload

</div>

---

## AGENTS.md and skills

<!-- columns: 45/55 -->

**Project AGENTS.md** says what the project is, how to run and test it, the rules that must not be broken, and where things live.

**Skills** are folders with a `SKILL.md`. The agent loads one only when its description matches the task.

|||

| Skill | Use |
|---|---|
| `beads` | Task tracking with `bd` |
| `land-the-plane` | Finish, verify, commit, push, sync |
| `clean-code` | Dead code and defect review |
| `marimo-*` | Notebook work |
| `omop-query` | SQL on OMOP CDM |

---

<!-- size: large -->

## Habits

- **Subagents** for parallel or exploratory work, so the main session's context stays clean
- **Worktrees** when two agents need to edit the same repo
- **Project plugins as guardrails**: lapidary blocks reads of PHI paths before any tool call runs

<!-- notes: Demo: open opencode in a project, ask it to explain the repo, show a skill being loaded, show /models. -->

---

<!-- layout: section-break -->
<!-- chapter: Beads -->
<!-- eyebrow: Part 4 -->

## Beads: an issue tracker agents can use

---

<!-- size: large -->

## Why Beads

- Agents forget everything between sessions
- TODO lists in chat are lost when the session ends
- Beads: issues with **dependencies** and **acceptance criteria**, used through a CLI by you and the agent

```box
title: Where the data lives
tone: muted
content: A local Dolt database, synced through your git remote on `refs/dolt/data`, separate from your code.
```

---

## Setup

<!-- columns: 2 -->

**You**

```sh
bd init        # DB, AGENTS.md, skill, hooks;
               # then commits
bd dolt push --yes
               # 1st push: adopts git origin
git push       # pushes that sync.remote commit
```

|||

**Teammates**

```sh
git clone <repo-url> && cd <repo>
bd bootstrap   # clones the issue DB
```

<div class="colloquium-footnote">
GitHub email privacy blocks <code>bd dolt push</code> (<code>GH007</code>) unless your <b>global</b> git email is the noreply address.
</div>

---

## Daily workflow

```sh
bd ready                                  # unblocked work, by priority
bd show code-setup-r6j.1                  # details + acceptance criteria
bd update code-setup-r6j.1 --claim        # assign to you + in_progress
bd create "Handle empty input" -t bug -p 1
bd dep add <issue> --blocked-by <blocker>
bd close code-setup-r6j.1 --reason "Done; verified by ..."
bd sync                                   # pull, check conflicts, push
```

Agents run `bd prime` at the start of a session to load the workflow.

---

<!-- size: large -->

## How I use it

- **Epics** with clear acceptance criteria
- Agents take `bd ready` work, **file follow-up issues** for anything out of scope, and close issues with **evidence**
- End of session: **"land the plane"** (verify, commit, push, `bd sync`)
- Human decisions stay open; agents must not mark them resolved

<!-- notes: Demo: bd ready in this repo, bd show the tutorial epic, bd graph for dependencies. -->

---

<!-- layout: section-break -->
<!-- chapter: marimo -->
<!-- eyebrow: Part 5 -->

## marimo: notebooks as plain Python files

---

<!-- size: large -->

## Why marimo for agent work

- Each notebook is a **plain `.py` file**, so it has readable diffs and agents edit it like any other code
- **Reactive**: dependent cells re-run automatically, so there is no hidden state
- The same file runs as a script, an app, or a notebook

```sh
uvx marimo edit --sandbox notebook.py    # deps stored inline
uvx marimo convert old.ipynb -o new.py   # convert from Jupyter
```

---

## marimo skills

| Skill | What it does |
|---|---|
| `marimo-notebook` | Writes notebooks in the correct format |
| `marimo-pair` | Works in your **live** session: same kernel, inspects variables, adds cells |
| `jupyter-to-marimo` | Converts Jupyter notebooks |
| `marimo-batch` | Prepares a notebook for scheduled runs |

<!-- notes: Demo: open a notebook, ask the agent (with marimo-pair) to plot a DataFrame, and watch the cell appear and run. -->

---

<!-- layout: section-break -->
<!-- chapter: MLflow -->
<!-- eyebrow: Part 6 -->

## MLflow: experiment tracking

---

<!-- size: large -->

## Give every result a run ID

- Log **parameters, metrics, models, and artifacts** for each experiment
- direnv selects the tracking server; scripts and marimo notebooks log runs
- Beads holds the task and acceptance criteria; MLflow holds experiment evidence
- Compare runs in the UI, and cite their IDs in the agent's report

---

## Start a local tracking server

```sh
uvx --from 'mlflow>=3.0,<4' mlflow server \
  --host 127.0.0.1 --port 5000 \
  --backend-store-uri sqlite:///mlflow.db \
  --artifacts-destination ./mlartifacts
```

In `.envrc`, then `direnv allow`:

```sh
export MLFLOW_TRACKING_URI="http://127.0.0.1:5000"
export MLFLOW_EXPERIMENT_NAME="agent-coding-demo"
export BEADS_ISSUE_ID="<issue-id>"  # optional run tag
```

Open **http://127.0.0.1:5000**. For remote agents, use a reachable team URI or run the server on that machine and tunnel the UI over SSH.

---

## Log and compare runs

```sh
uv run examples/mlflow_tracking.py --n-estimators 10
uv run examples/mlflow_tracking.py --n-estimators 100
```

- Public Iris dataset; fixed validation split and seed
- Logs validation accuracy, confusion matrix, fitted model, and run ID
- Tags the dataset, optional Beads issue, and available git revision
- Select both runs in the UI to compare them; more trees may give the same accuracy

<!-- notes: Demo: start the local tracking server, run both commands, open agent-coding-demo in the UI and compare runs. The script has inline dependencies that uv installs. -->

---

## In a script or marimo notebook

```python
import mlflow

mlflow.set_experiment("my-project")
with mlflow.start_run(run_name="baseline") as run:
    mlflow.log_params({"seed": 42, "learning_rate": 0.01})
    # Train and evaluate, then log the measured result:
    mlflow.log_metric("validation_accuracy", validation_accuracy)
    mlflow.log_artifact("figures/validation.png")
    print(run.info.run_id)
```

In a reactive notebook, use a run button or dedicated training cell so display changes do not trigger new experiments.

---

<!-- size: large -->

## Agent workflow

- Use **`MlflowClient`** with the same tracking URI to retrieve run metrics and artifacts
- Ask: "Compare these two run IDs and cite their metrics in the Beads issue"
- Compare the same dataset version, split, and metric definition
- Iterate on validation data; use the final test split once
- Log only artifacts approved for the server; keep credentials in your secret store

<!-- notes: The README includes a MlflowClient search example. Tracking provides evidence; acceptance checks still decide correctness. -->

---

<!-- layout: section-break -->
<!-- chapter: Verification -->
<!-- eyebrow: Part 7 -->

## Verification: an agent saying "done" proves nothing

---

<!-- size: large -->

## Define "correct" first

- Put the **acceptance criteria in the Beads issue** before the agent starts
- For larger projects, write an **acceptance suite** first. The agent may not change the expected outputs

```sh
uv run --no-sync python tools/acceptance.py --validate
uv run --no-sync python tools/acceptance.py --epic copal-6ol --require-all
```

---

## Make checking one command

In the project `AGENTS.md`:

```md
## Verify
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

The agent should never have to guess how to test.

---

<!-- size: large -->

## Ask for evidence, not summaries

- "Run the tests and **show me the output**"
- Bug fixes: **write a failing test first**, show it fail, then show it pass
- UI: screenshot in `herdr-web-browser`, then check the console and network
- Data and ML: **every reported metric cites an MLflow run ID**; the test split is used once

---

## Worked example: an eval set guides the code

<!-- columns: 45/55 -->

<div class="text-sm">

1. **Baseline** rules: strict F1 0.848
2. **LLM, prompt v1**: 0.824, *worse*
3. Read errors from MLflow: discontinued and family members' drugs listed; brand and device names
4. **Failing tests** for those 4 cases; all fail on v1
5. **Prompt v2** states the labelling rules; the scorer is unchanged
6. All tests pass; two v2 runs score 1.000; `compare` shows 4 fixed, 0 broken

</div>

|||

```chart
type: bar
height: 340
data:
  labels: [baseline, llm-v1, llm-v2 a, llm-v2 b]
  datasets:
    - label: strict F1 (dev, 16 synthetic notes)
      data: [0.848, 0.824, 1.0, 1.0]
      color: "#4e2a84"
options:
  scales:
    y:
      min: 0
      max: 1
```

<!-- notes: Demo: uv run code-setup eval --prompt v1, open the run in MLflow, read predictions.json, then MEDEVAL_RUN_PAID=1 uv run pytest -m llm with v1 to show the failures, switch to v2, rerun, and code-setup compare. Then, once, the test split with --final. -->

---

## The loop in commands

```sh
uv run pytest -q                               # offline checks, about 2 s
uv run code-setup eval --prompt v1             # logs a run; prints errors
MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q     # known hard cases + dev gate
uv run code-setup compare <run-v1> <run-v2>    # metric deltas, fixed/broke
uv run code-setup eval --split test --final    # once, configuration frozen
```

```box
title: Rules in AGENTS.md
tone: muted
content: Iterate on dev only. Fix the prompt or extractor, never the scorer or the labels. Add new prompt versions. Never lower the gate. Cite run IDs.
```

---

<!-- size: large -->

## Guardrails and review

- **Plugins and hooks** that block dangerous tool calls, so safety doesn't depend on the agent following instructions
- **Locked dependencies** and **CI** that runs the same Verify commands
- **Fresh subagent or a different model** reviews the diff against the acceptance criteria
- **Read the tests yourself**: check what they assert, not only that they pass

---

<!-- layout: section-break -->
<!-- chapter: Template -->
<!-- eyebrow: Part 8 -->

## A new project with everything in place

---

<!-- rows: 22/78 -->

## Create a project

```sh
uvx copier copy --trust gh:NUCATS-D3/agent-project-template cohort-notes
```

===

<!-- row-columns: 50/50 -->

<div class="text-sm">

| It asks | It sets |
|---|---|
| Azure key set | `use azure AIDA`, OpenCode model |
| Other tokens | `use secrets tokens HF_TOKEN` |
| MLflow experiment | `MLFLOW_EXPERIMENT_NAME` |
| marimo notebook? | `notebooks/explore.py` |

</div>

|||

<div class="text-sm">

**Then it runs** (`--trust`):

1. `git init`, `uv lock`, the PHI check
2. a first commit
3. `bd init` (its own commit)
4. `direnv allow`

Later: `uvx copier update --trust` brings template improvements in.

</div>

<!-- notes: Demo: create cohort-notes with the AIDA key set; show the questions and the setup output; uv run pytest -q; open opencode and show the AIDA model; bd create a first issue. -->

---

## Publish, and teammates join

<!-- columns: 50/50 -->

**You**

```sh
gh repo create NUCATS-D3/cohort-notes \
  --private --source . --push
bd dolt push --yes   # first time
git push
```

|||

**Each teammate**

```sh
gh repo clone NUCATS-D3/cohort-notes
cd cohort-notes
cp .envrc.example .envrc
direnv allow
sh scripts/install-hooks.sh
bd bootstrap
uv sync && uv run pytest -q
```

---

## The PHI check on every commit

```text
Possible PHI, secrets, or data files (matched text not shown):
  data/cohort.csv: data-file (.csv files may hold patient data or credentials)
  notes.md:3: date-of-birth

Commit blocked. Remove the data, or if it is synthetic, add the path to
.sensitive-allow or mark the line 'sensitive-scan: allow'.
```

<div class="text-sm">

- Finds SSNs, MRNs, dates of birth, phone numbers, patient emails, API keys, and data files (`.csv`, `.parquet`, databases, DICOM)
- Shows **file, line, and rule, never the value**, so PHI doesn't reach terminal or agent logs
- **Never `--no-verify`**: CI repeats the check on every file
- A guardrail, not de-identification: it cannot recognise names or free text

</div>

<!-- notes: Demo: stage a synthetic CSV and a note with a DOB line, commit, and show the block. Then add the fixture path to .sensitive-allow to show the synthetic-data route. -->

---

<!-- chapter-bar: hide -->

<!-- size: large -->

## Getting started

1. `brew install direnv uv beads gh node`; `gh auth login`; clone the repo
2. Keys in `~/.config/secrets/`, helpers in `~/.config/direnv/lib/`, `use azure` in `.envrc`
3. Install opencode 2 and copy `examples/opencode.json`
4. Install herdr, then `herdr integration install opencode`
5. Skills: copy `beads` + `land-the-plane`; `npx skills add` `marimo-notebook` and `marimo-pair`
6. New project: `uvx copier copy --trust gh:NUCATS-D3/agent-project-template x`
7. Start MLflow and run `examples/mlflow_tracking.py`
8. Take one issue from `bd ready` to "land the plane"

<div class="colloquium-footnote">
Everything is in the README: github.com/NUCATS-D3/code-setup
</div>
