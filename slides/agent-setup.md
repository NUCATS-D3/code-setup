---
marp: true
theme: rose-pine
size: 16:9
paginate: true
title: My agent coding setup
author: Will Thompson
footer: 'NUCATS D3 · My agent coding setup'
style: |
  section { padding: 56px 64px; font-size: 26px; }
  header { color: var(--subtle); letter-spacing: 0.04em; }
  footer { color: var(--muted); font-size: 16px; }
  h1 { margin-bottom: 20px; font-size: 40px; }
  section.lead { justify-content: center; }
  section.lead h1 { font-size: 60px; margin-bottom: 20px; }
  section.lead p { color: var(--subtle); }
  section.lead .eyebrow { color: var(--gold); font-size: 22px; letter-spacing: 0.12em; text-transform: uppercase; margin: 0; }
  li { color: var(--text); }
  p { font-weight: normal; }
  .hljs-subst { color: var(--text); }
  pre { font-size: 19px; line-height: 1.35; }
  table { font-size: 22px; }
  th { background: var(--overlay); color: var(--text); border-color: var(--highlight-high); }
  td { background: var(--surface); color: var(--text); border-color: var(--highlight-high); }
  tr:nth-child(2n) td { background: var(--highlight-low); }
  .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 36px; }
  .cols.narrow-left { grid-template-columns: 45fr 55fr; }
  .cols.wide-left { grid-template-columns: 55fr 45fr; }
  .small { font-size: 21px; }
  section.credits p { font-size: 20px; line-height: 1.35; margin: 0 0 16px; }
  .small pre { font-size: 17px; }
  .note, p.note { font-size: 18px; color: var(--subtle); }
  .box { margin-top: 18px; padding: 10px 18px; border-left: 6px solid var(--foam); background: var(--surface); font-size: 22px; }
  .box p { margin: 4px 0; }
  .box strong { color: var(--foam); }
  .bars { margin-top: 8px; }
  .bars .row span { color: var(--text); }
  .bars .row { display: grid; grid-template-columns: 120px 1fr; align-items: center; gap: 12px; margin: 10px 0; font-size: 20px; }
  .bars .bar { background: var(--iris); color: var(--base); font-weight: bold; padding: 6px 10px; text-align: right; border-radius: 3px; }
  .bars .caption { font-size: 17px; color: var(--subtle); margin-top: 6px; }
---

<!-- _class: lead -->
<!-- _paginate: false -->
<!-- _footer: '' -->

<p class="eyebrow">Team tutorial</p>

# My agent coding setup

Will Thompson · NUCATS D3 · December 2026

<p class="note"><a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · Original code under MIT · <a href="https://github.com/NUCATS-D3/code-setup#reuse-and-credits">Source and credits</a></p>

<!--
The full written version is the book built from NUCATS-D3/code-setup. These slides follow it section by section.
-->

---

# Agenda

| Topic | What it gives you | Time |
|---|---|---|
| direnv | Keys and settings that load per project | 5 min |
| herdr or Orca | Persistent sessions or a Git checkout per task | 10 min |
| OpenCode | The agent: models, instructions, skills, plugins | 10 min |
| Beads | An issue tracker that agents use and that lasts | 10 min |
| marimo | Reactive notebooks stored as plain `.py` files | 5 min |
| MLflow | Traceable experiment runs and comparisons | 10 min |
| Verification | Checking agent work before you trust it | 10 min |
| Template | Project setup and clinical review | 10 min |

<p class="note">70 minutes of material + 15 minutes for transitions and questions</p>

---

# How the pieces fit together

```text
cd into a project ──► direnv loads that project's keys and endpoints
        │
        ▼
herdr ──► persistent terminals    OR    Orca ──► separate Git worktrees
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

# Working with clinical data

| Activity | Default practice |
|---|---|
| Develop and test | Use synthetic fixtures in a separate coding workspace |
| Ask an agent | Share code, approved schemas and cleared summaries |
| Process records | An authorized operator runs reviewed code in approved compute |
| Track experiments | Agree on destinations, aggregate metrics and retention |
| Write issues | Describe behavior without patient details |
| Release results | Obtain human clinical and output review |

**Before using records**, confirm the purpose, data access and approvals with the project owner.

---

<!-- _class: lead -->
<!-- header: 'Part 1 · direnv' -->
<!-- _header: '' -->

<p class="eyebrow">Part 1</p>

# direnv: per-project environment variables

---

# What direnv does

<div class="cols wide-left">
<div>

- `cd` into a directory with a `.envrc`, and its variables are exported
- `cd` out, and they are removed
- The agent starts in your shell, so it uses **that directory's** key and endpoint
- Different projects can use different Azure resources without changing agent config

</div>
<div>

```sh
# ~/.zshrc
eval "$(direnv hook zsh)"
```

<div class="box">

**direnv allow**

Required for every new or changed `.envrc`.

</div>

</div>
</div>

---

# Azure example with two local key sets

<div class="cols">
<div>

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

</div>
<div>

**A project's `.envrc`**

```sh
# exports AZURE_OPENAI_API_KEY etc.,
# IIL and AIDA are example names
use azure IIL
```

`use azure` and `use secrets tokens HF_TOKEN` are short helpers in `~/.config/direnv/lib/`.

direnv loads only the **nearest** `.envrc`; `source_up` inherits from the parent.

</div>
</div>

---

# Rules

- **No keys in `.envrc`.** It names a key set; keys live in the secrets file
- **One place to rotate**: edit the secrets file, and every project picks it up
- Still ignore `.envrc` in git; commit an `.envrc.example`
- Agents can read files, so give them keys you can revoke easily

<!--
Demo. examples/direnv-demo (fake keys only; script in its README). cd into the parent, team-default, project-a, project-b and run ../show-env.sh in each; point out names-only output, source_up inheritance in project-a, and HF_TOKEN unset in project-b.
-->

---

<!-- _class: lead -->
<!-- header: 'Part 2 · Workspaces' -->
<!-- _header: '' -->

<p class="eyebrow">Part 2</p>

# Choose a workspace

| Track | What to show |
|---|---|
| **2A · herdr** | Reconnect to an agent running in a terminal on a server |
| **2B · Orca** | Compare the same file in two independent Git checkouts |

<!--
Choose one ten-minute demo. For Orca skip to “Orca and Git worktrees”.
Both tracks continue with Part 3, OpenCode.
-->

---

<!-- header: 'Part 2A · herdr' -->

# What herdr does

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

# Plugins

| Plugin | What it gives you |
|---|---|
| `herdr-web-browser` | Browser pane; agents can screenshot it and read its console and network |
| `herdr-file-viewer` | A git-aware file viewer in a split pane |
| `vscode-herdr-cockpit` | Opens the workspace in VS Code, Cursor, or Positron to review diffs |
| `dbx` | Browse and query PostgreSQL, SQLite, and DuckDB |
| `herdr-marimo` | Pair with a live notebook using `marimo-plugin --pair` (NUCATS-D3 only) |

---

# Remote access

Run herdr **on the server** and attach from your laptop. Agents keep running while your laptop sleeps.

```sh
herdr --remote user@server                  # one-off attach over SSH
herdr machine add user@server --label lab-server
herdr machine status                        # check without prompting for auth
```

- Use `ControlMaster` / `ControlPersist` in `~/.ssh/config` so you aren't asked to authenticate every time
- Agents on the server need their own `.envrc` files there

<!--
No demo here; the remote demo is on the next slide, in the desktop app. If asked: terminal herdr needs its remote server running first (herdr --remote lab-server --session default).
-->

---

# Remote machines in the desktop app

<div class="cols">
<div>

**In the app**

1. Sidebar machine menu (or **Settings**) → **Add machine**
2. Pick a host from `~/.ssh/config`, or type `user@server`
3. Click the machine's workspaces in the sidebar

</div>
<div>

**If it needs a password, host key, or install**

```sh
hc machine add lab-server
hc machine ls          # "connected"
hc machine login lab-server
```

<div class="box">

**Separate from terminal herdr**

The app runs on herdr-core (`hc`), with its own machine list and probably its own sessions. Pick one for each server.

</div>

</div>
</div>

<!--
Demo. In the Herdr app, open a workspace on lab-server, start opencode in a project there, show its status in the sidebar next to local agents, close and reopen the app: the remote agent is still running. Use your own SSH alias in place of lab-server. Connect to a VPN if required and check that hc machine ls shows "connected". Fallback: show the steps on a local workspace.
After the demo skip the Orca slides and go to Part 3, OpenCode.
The app's install is curl -fsSL https://releases.herdr.dev/app/install.sh | sh
-->

---

<!-- header: 'Part 2B · Orca' -->

# Orca and Git worktrees

- Keep your original checkout open for review
- Give the agent a second directory and branch for its edits
- Each workspace groups its terminals, agent sessions and browser tabs

```sh
# From the tutorial clone in an Orca terminal
orca repo add --path "$PWD"    # once per project
orca worktree create --repo "path:$PWD" --name notebook-demo --no-parent --activate
```

<!--
Start Orca before the talk. Skip repo add if already registered. Use a fresh worktree name on repeat runs.
On Linux outside Orca use orca-ide. If creation is unavailable, show git worktree list in a prepared clone.
-->

---

# Which checkout is the agent editing?

In the new workspace, check the path and branch.

```sh
orca worktree current
git worktree list
git status -sb
```

Save a sentence in `README.md`. Compare both terminals.

```sh
git diff -- README.md
```

Only the new checkout should show the sentence.

<!--
Undo the sentence and save. Check the diff again. The two directories share history.
Ignored files such as .envrc and .venv may be absent. Use uv sync --locked for the offline examples.
If configured, open opencode here and ask for the branch and a read-only explanation of the clinic picker.
For chapter 5, the optional NUCATS-D3 plugin adds “marimo: Open notebook” to Orca's command palette.
-->

---

<!-- _class: lead -->
<!-- header: 'Part 3 · OpenCode' -->
<!-- _header: '' -->

<p class="eyebrow">Part 3</p>

# OpenCode: the coding agent

---

# Where things live

```text
~/.config/opencode/
├── opencode.json     # providers, default model
├── AGENTS.md         # global instructions (keep it short)
└── plugins/          # e.g. herdr-agent-state.js
~/.agents/skills/     # skills shared by OpenCode, Claude Code, Codex
<project>/AGENTS.md   # project operating manual
```

---

# Keys from files, one provider per resource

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

<div class="small">

- OpenCode's **background service ignores your terminal's environment**: a fake key exported in the terminal still got an answer
- So providers read the **same key files** as direnv, and each resource is its own provider
- A project picks a resource by picking a model: `{"model": "azure-claude-aida/claude-opus-5-5"}` in its `opencode.json`
- After rotating a key: `touch ~/.config/opencode/opencode.json` to reload

</div>

---

# AGENTS.md and skills

<div class="cols narrow-left">
<div>

**Project AGENTS.md** says what the project is, how to run and test it, the rules that must not be broken, and where things live.

**Project skills** include `land-the-plane` and Beads setup. Copier offers evaluation and clinical guidance.

**Machine skills** such as marimo and OMOP require separate installation.

</div>
<div>

| Skill | Use |
|---|---|
| `beads` | Task tracking with `bd` |
| `land-the-plane` | Finish, verify, commit, push, sync |
| `clean-code` | Dead code and defect review |
| `marimo-*` | Notebook work |
| `omop-query` | SQL on OMOP CDM |

</div>
</div>

---

# Habits

- **Subagents** for parallel or exploratory work, so the main session's context stays clean
- **Worktrees** when two agents need to edit the same repo
- **Project plugins as guardrails**: lapidary blocks reads of PHI paths before any tool call runs

<!--
Demo. Open opencode in a project, ask it to explain the repo, show a skill being loaded, show /models.
-->

---

<!-- _class: lead -->
<!-- header: 'Part 4 · Beads' -->
<!-- _header: '' -->

<p class="eyebrow">Part 4</p>

# Beads: an issue tracker agents can use

---

# Why Beads

- Agents forget everything between sessions
- TODO lists in chat are lost when the session ends
- Beads: issues with **dependencies** and **acceptance criteria**, used through a CLI by you and the agent

<div class="box">

**Where the data lives**

A local Dolt database, synced through your git remote on `refs/dolt/data`, separate from your code.

</div>

---

# Setup

<div class="cols">
<div>

**You**

```sh
bd init        # DB, AGENTS.md, skill, hooks;
               # then commits
bd dolt push --yes
               # 1st push: adopts git origin
git push       # pushes that sync.remote commit
```

</div>
<div>

**Teammates**

```sh
git clone <repo-url> && cd <repo>
bd bootstrap   # clones the issue DB
```

<p class="note">GitHub email privacy blocks <code>bd dolt push</code> (<code>GH007</code>) unless your <b>global</b> git email is the noreply address.</p>

</div>
</div>

---

# Daily workflow

```sh
bd ready                                  # unblocked work, by priority
bd show demo-1.1                          # details + acceptance criteria
bd update demo-1.1 --claim                # assign to you + in_progress
bd create "Handle empty input" -t bug -p 1
bd dep add <issue> --blocked-by <blocker>
bd close demo-1.1 --reason "Done; verified by ..."
bd sync                                   # pull, check conflicts, push
```

Agents run `bd prime` at the start of a session to load the workflow.

---

# Beads Viewer (`bv`)

```sh
brew install beads_viewer    # once, with Homebrew
bv                           # in a Beads project
```

| From the issue list | Keys |
|---|---|
| Move and inspect | `j` / `k`, then `Enter` |
| See ready work | `r` |
| Open the board or dependency graph | `b` or `g` |
| Help, back, quit | `?`, `Esc`, `q` |

For agents, `bv --robot-next` returns one suggestion as JSON.

<!--
In the scratch repo from examples/beads-demo, press g to trace the loader, chart and summary. Press Esc, then r. Quit before running the bd commands on the next slide. After closing demo-1.1, reopen bv and press r to show demo-1.2. Keep the generated JSONL snapshot out of Git.
-->

---

# How I use it

- **Epics** with clear acceptance criteria
- Agents take `bd ready` work, **file follow-up issues** for anything out of scope, and close issues with **evidence**
- End of session: **"land the plane"** (verify, commit, push, `bd sync`)
- Human decisions stay open; agents must not mark them resolved

<!--
Demo. examples/beads-demo: run setup.sh, cd into the demo repo, and follow the script in its README (bd ready, bd show, bd graph, claim, close, bd ready again). It never touches this repo's issues.
-->

---

<!-- _class: lead -->
<!-- header: 'Part 5 · marimo' -->
<!-- _header: '' -->

<p class="eyebrow">Part 5</p>

# marimo: notebooks as plain Python files

---

# Why marimo for agent work

- Each notebook is a **plain `.py` file**, so it has readable diffs and agents edit it like any other code
- **Reactive**: dependent cells re-run automatically, so there is no hidden state
- The same file runs as a script, an app, or a notebook

```sh
uvx marimo edit --sandbox notebook.py    # deps stored inline
uvx marimo convert old.ipynb -o new.py   # convert from Jupyter
```

---

# marimo skills

| Skill | What it does |
|---|---|
| `marimo-notebook` | Writes notebooks in the correct format |
| `marimo-pair` | Works in your **live** session: same kernel, inspects variables, adds cells |
| `jupyter-to-marimo` | Converts Jupyter notebooks |
| `marimo-batch` | Prepares a notebook for scheduled runs |

<!--
Demo. Open a notebook, ask the agent (with marimo-pair) to plot a DataFrame, and watch the cell appear and run.
-->

---

<!-- _class: lead -->
<!-- header: 'Part 6 · MLflow' -->
<!-- _header: '' -->

<p class="eyebrow">Part 6</p>

# MLflow: experiment tracking

---

# Give every result a run ID

- Log **parameters, metrics, models, and artifacts** for each experiment
- direnv selects the tracking server; scripts and marimo notebooks log runs
- Beads holds the task and acceptance criteria; MLflow holds experiment evidence
- Compare runs in the UI, and cite their IDs in the agent's report

---

# Start a local tracking server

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

# Log and compare runs

```sh
uv run examples/mlflow_tracking.py --n-estimators 10
uv run examples/mlflow_tracking.py --n-estimators 100
```

- Public Iris dataset; fixed validation split and seed
- Logs validation accuracy, confusion matrix, fitted model, and run ID
- Tags the dataset, optional Beads issue, and available git revision
- Select both runs in the UI to compare them; more trees may give the same accuracy

<!--
Demo. Start the local tracking server, run both commands, open agent-coding-demo in the UI and compare runs. The script has inline dependencies that uv installs.
-->

---

# In a script or marimo notebook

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

# Agent workflow

- Use **`MlflowClient`** with the same tracking URI to retrieve run metrics and artifacts
- Ask: "Compare these two run IDs and cite their metrics in the Beads issue"
- Compare the same dataset version, split, and metric definition
- Iterate on validation data; use the final test split once
- Log only artifacts approved for the server; keep credentials in your secret store

<!--
The book's MLflow chapter includes a MlflowClient search example. Tracking provides evidence; acceptance checks still decide correctness.
-->

---

<!-- _class: lead -->
<!-- header: 'Part 7 · Verification' -->
<!-- _header: '' -->

<p class="eyebrow">Part 7</p>

# Verification: an agent saying "done" proves nothing

---

# Define "correct" first

- Put the **acceptance criteria in the Beads issue** before the agent starts
- For larger projects, write an **acceptance suite** first. The agent may not change the expected outputs

```sh
uv run --no-sync python tools/acceptance.py --validate
uv run --no-sync python tools/acceptance.py --epic copal-6ol --require-all
```

---

# Make checking one command

In the project `AGENTS.md`:

```md
## Verify
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

The agent should never have to guess how to test.

---

# Ask for evidence, not summaries

- "Run the tests and **show me the output**"
- Bug fixes: **write a failing test first**, show it fail, then show it pass
- UI: capture the page in herdr or Orca and check the console and network
- Data and ML: **every reported metric cites an MLflow run ID**; the test split is used once

---

# Worked example: an eval set guides the code

<div class="cols narrow-left">
<div class="small">

1. **Baseline** rules: strict F1 0.848
2. **LLM, prompt v1**: 0.824, *worse*
3. Read errors from MLflow: discontinued and family members' drugs listed; brand and device names
4. **Failing tests** for those 4 cases; all fail on v1
5. **Prompt v2** states the labelling rules; the scorer is unchanged
6. All tests pass; two v2 runs score 1.000; `compare` shows 4 fixed, 0 broken

</div>
<div class="bars">

<div class="row"><span>baseline</span><div class="bar" style="width: 84.8%">0.848</div></div>
<div class="row"><span>llm-v1</span><div class="bar" style="width: 82.4%">0.824</div></div>
<div class="row"><span>llm-v2 a</span><div class="bar" style="width: 100%">1.000</div></div>
<div class="row"><span>llm-v2 b</span><div class="bar" style="width: 100%">1.000</div></div>
<p class="caption">Strict F1 on 16 synthetic dev notes<br>MLflow runs in chart order<br>b432ceb4 · 29203187 · 15a34442 · f06bbdf4</p>

</div>
</div>

<!--
Demo. uv run code-setup eval --prompt v1, open the run in MLflow, read predictions.json, then MEDEVAL_PROMPT=v1 MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q to show the failures, rerun without MEDEVAL_PROMPT (v2), and code-setup compare. Show the existing final run ec4d3c10aa294f2088b104728f3ca21c. Keep all live runs on dev.
-->

---

# The loop in commands

```sh
uv run pytest -q                               # offline checks
uv run code-setup eval --prompt v1             # paid dev run with synthetic notes
MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q     # known hard cases + dev gate
uv run code-setup compare <run-v1> <run-v2>    # metric deltas, fixed/broke
# In MLflow, open the recorded final run ec4d3c10aa294f2088b104728f3ca21c
```

<div class="box">

**Rules in AGENTS.md**

Iterate on dev only. Fix the prompt or extractor, never the scorer or the labels. Add new prompt versions. Never lower the gate. Cite run IDs.

</div>

---

# Guardrails and review

- **Plugins and hooks** that block dangerous tool calls, so safety doesn't depend on the agent following instructions
- **Locked dependencies** and **offline CI** for pull requests and pushes to main
- **Fresh subagent or a different model** reviews the diff against the acceptance criteria
- **Read the tests yourself**: check what they assert, not only that they pass

---

<!-- _class: lead -->
<!-- header: 'Part 8 · Template' -->
<!-- _header: '' -->

<p class="eyebrow">Part 8</p>

# A Python starter with optional clinical guidance

---

# Create a project

```sh
uvx copier copy --trust --defaults --vcs-ref v0.3.0 \
  https://github.com/NUCATS-D3/agent-project-template.git cohort-notes
```

<div class="cols small">
<div>

| Optional settings | Effect |
|---|---|
| Azure key set | Off by default |
| Other tokens | `use secrets tokens HF_TOKEN` |
| MLflow experiment | `MLFLOW_EXPERIMENT_NAME` |
| Clinical project? | Owner checklist and clinical skill |
| Evaluation skills? | Scoring and MLflow guidance |
| marimo notebook? | `notebooks/explore.py` |

</div>
<div>

**Then it runs** (`--trust`):

1. `git init`, `uv lock`, the PHI check
2. a first commit
3. `bd init` (its own commit)
4. `direnv allow`

Omit `--defaults` to choose options. No sign-in needed.

</div>
</div>

<!--
Demo. Review the setup tasks first. Add -d clinical_project=true before the URL to include the clinical checklist. Keep Azure at none. Enter cohort-notes, show docs/readiness.md and the local role skills, run uv sync --locked and uv run pytest -q, then create a Beads issue.
-->

---

# Optional private sharing on GitHub

<div class="cols">
<div>

**You**

```sh
gh auth login
gh repo create cohort-notes \
  --private --source . --push
bd dolt push --yes   # first time
git push
```

</div>
<div>

**Each teammate** (replace `OWNER`)

```sh
gh auth login
gh repo clone OWNER/cohort-notes
cd cohort-notes
cp .envrc.example .envrc
direnv allow
sh scripts/install-hooks.sh
bd bootstrap
uv sync --locked && uv run pytest -q
```

</div>
</div>

---

# What the pre-commit check covers

```text
Possible PHI, secrets, or data files (matched text not shown):
  data/cohort.csv: data-file (.csv files may hold patient data or credentials)
  notes.md:3: date-of-birth

Commit blocked. Remove the data, or if it is synthetic, add the path to
.sensitive-allow or mark the line 'sensitive-scan: allow'.
```

<div class="small">

- Finds SSNs, MRNs, dates of birth, phone numbers, patient emails, API keys, and data files (`.csv`, `.parquet`, databases, DICOM)
- Shows **file, line and rule** and omits the matched value. Keep paths free of identifiers.
- Install the hook in each clone. CI scans tracked files on pull requests and pushes to main.
- Names and free text can escape detection. Model requests, notebook output and MLflow artifacts need separate review.

</div>

<!--
Demo. Stage a synthetic CSV and a note with a DOB line, commit, and show the block. Unstage the note with git restore --staged notes.md. Use git mv to move the staged CSV into tests/fixtures/synthetic/. As the human presenter, allow only its exact synthetic path, stage .sensitive-allow and retry the commit.
-->

---

<!-- header: '' -->

# Getting started

1. Install Git and uv. Clone the examples over HTTPS.
2. Run `uv sync --locked` and `uv run pytest -q`.
3. Try the direnv demo with fake keys or run MLflow locally.
4. Install Python 3, Beads and direnv for the project template.
5. Use the v0.3.0 command in chapter 8. Keep Azure off for local work.
6. Run the new project's tests and check `bd ready`.
7. Add a model provider or a private GitHub remote only when needed.

<p class="note"><a href="https://nucats-d3.github.io/code-setup/getting-started/">Open the setup checklist</a></p>

---

<!-- _class: credits -->

# Slide theme credits

[Rosé Pine for Marp](https://github.com/rainbowflesh/Rose-Pine-For-Marp) by rainbowflesh, via [marp-community-themes](https://github.com/rnd195/marp-community-themes). We removed two unused CSS imports.

Copyright (c) 2023 Rosé Pine For Marp · Copyright (c) 2022 rnd195

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
