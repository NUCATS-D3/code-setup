# My agent coding setup

direnv · herdr · OpenCode · Beads · marimo · verification

<p class="small">Will Thompson · NUCATS D3</p>

Note: The full written version is the README in NUCATS-D3/code-setup. These slides follow it section by section.

---

## Agenda

| # | Topic | What it gives you | Time |
|---|---|---|---|
| 1 | direnv | Keys and settings that load per project directory | 5 min |
| 2 | herdr | One workspace for many agents, local or remote | 10 min |
| 3 | OpenCode | The agent: models, instructions, skills, plugins | 10 min |
| 4 | Beads | An issue tracker that agents use and that lasts | 10 min |
| 5 | marimo | Reactive notebooks stored as plain `.py` files | 5 min |
| 6 | Verification | Checking agent work before you trust it | 10 min |

---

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
        └──► tests, acceptance suite, review  (evidence the work is correct)
```

---

<!-- .slide: class="section-title" -->
# 1. direnv

Per-project environment variables

--

## What it does

- `cd` into a directory with a `.envrc`, and its variables are exported
- `cd` out, and they are removed
- The agent starts in your shell, so it uses **that directory's** key and endpoint
- Different projects can use different Azure resources, without changing agent config

```sh
# ~/.zshrc
eval "$(direnv hook zsh)"
```

--

## A `.envrc`

```sh
source_up        # optional: load the parent directory's .envrc first

export AZURE_OPENAI_ENDPOINT="https://<res>.services.ai.azure.com/openai/v1"
export AZURE_OPENAI_API_KEY="..."

export AZURE_ANTHROPIC_ENDPOINT="https://<res>.services.ai.azure.com/anthropic/v1"
export AZURE_ANTHROPIC_API_KEY=${AZURE_OPENAI_API_KEY}
```

```sh
direnv allow     # required for every new or changed .envrc
```

direnv loads only the **nearest** `.envrc`. Use `source_up` to inherit from the parent.

--

## Rules

- **Never commit `.envrc`.** Ignore it in git and commit an `.envrc.example`
- Better: read keys from macOS Keychain

  `export KEY=$(security find-generic-password -s azure-openai -w)`

- Agents can read files, so give them keys you can revoke easily

Note: Demo: cd into a demo directory and watch "direnv: export +AZURE_..."; cd out and watch the variables unload. Use the dummy-key demo directory, not a real project.

---

<!-- .slide: class="section-title" -->
# 2. herdr

A terminal workspace for agents

--

## What it does

- A persistent terminal multiplexer (like tmux), built for coding agents
- Workspaces, tabs, and panes; the **sidebar shows each agent's state**
- Sessions keep running after you close the window; reattach from anywhere

```sh
herdr                        # launch or attach to the default session
herdr --session analysis     # a separate named session
herdr integration install opencode   # agent state hook
herdr integration status     # check after every herdr update
```

--

## Plugins

| Plugin | What it gives you |
|---|---|
| `herdr-web-browser` | Browser pane; agents can screenshot it and read its console and network |
| `herdr-file-viewer` | A git-aware file viewer in a split pane |
| `vscode-herdr-cockpit` | Opens the workspace in VS Code, Cursor, or Positron to review diffs |
| `dbx` | Browse and query PostgreSQL, SQLite, and DuckDB |

--

## Remote access

Run herdr **on the server** and attach from your laptop. Agents keep running
while your laptop sleeps.

```sh
herdr --remote user@server                # one-off attach over SSH
herdr machine add user@server --label gpu-box
herdr machine status                      # check without prompting for auth
```

- Use `ControlMaster` / `ControlPersist` in `~/.ssh/config` so you aren't asked to authenticate every time
- Agents on the server need their own `.envrc` files there

Note: Demo: two opencode panes on different issues, then show the sidebar status. Detach, then attach to the remote session.

---

<!-- .slide: class="section-title" -->
# 3. OpenCode

The coding agent

--

## Where things live

```text
~/.config/opencode/
├── opencode.json     # providers, default model
├── AGENTS.md         # global instructions (keep it short)
└── plugins/          # e.g. herdr-agent-state.js
~/.agents/skills/     # skills shared by OpenCode, Claude Code, Codex
<project>/AGENTS.md   # project operating manual
```

--

## No keys in the config file

```json
"azure-claude": {
  "canonical": "anthropic",
  "env": ["AZURE_ANTHROPIC_API_KEY"],
  "package": "@opencode/ai/providers/anthropic",
  "settings": { "baseURL": "https://<res>.services.ai.azure.com/anthropic/v1" },
  "models": { "claude-opus-5-5": { "name": "Claude Opus 5.5" } }
}
```

The config names the environment variable, and direnv supplies the key. Without an `.envrc`, the agent has no key. That is deliberate.

--

## AGENTS.md and skills

**Project AGENTS.md** says what the project is, how to run and test it, the rules that must not be broken, and where things live.

**Skills** are folders with a `SKILL.md`. The agent loads one only when its description matches the task.

| Skill | Use |
|---|---|
| `beads` | Task tracking with `bd` |
| `land-the-plane` | Finish, verify, commit, push, sync |
| `clean-code` | Dead code and defect review |
| `marimo-*` | Notebook work |
| `omop-query` | SQL on OMOP CDM |

--

## Habits

- **Subagents** for parallel or exploratory work, so the main session's context stays clean
- **Worktrees** when two agents need to edit the same repo
- **Project plugins as guardrails**: lapidary blocks reads of PHI paths before any tool call runs

Note: Demo: open opencode in a project, ask it to explain the repo, show a skill being loaded, show /models.

---

<!-- .slide: class="section-title" -->
# 4. Beads (`bd`)

An issue tracker agents can use

--

## Why

- Agents forget everything between sessions
- TODO lists in chat are lost when the session ends
- Beads: issues with **dependencies** and **acceptance criteria**, used through a CLI by you and the agent
- Data is in a local Dolt database, synced through your git remote on `refs/dolt/data`, separate from your code

--

## Setup

```sh
bd init         # DB, AGENTS.md, skill, hooks; then commits
bd dolt push    # first push: adopts the git origin
```

Teammates:

```sh
git clone https://github.com/NUCATS-D3/<repo>.git && cd <repo>
bd bootstrap    # clones the issue database
```

> GitHub email privacy blocks `bd dolt push` (`GH007`) unless your **global** git email is the noreply address.

--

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

--

## How I use it

- **Epics** with clear acceptance criteria
- Agents take `bd ready` work, **file follow-up issues** for anything out of scope, and close issues with **evidence**
- End of session: **"land the plane"** (verify, commit, push, `bd sync`)
- Human decisions stay open; agents must not mark them resolved

Note: Demo: bd ready in this repo, bd show the tutorial epic, bd graph for dependencies.

---

<!-- .slide: class="section-title" -->
# 5. marimo

Notebooks as plain Python files

--

## Why marimo for agent work

- Each notebook is a **plain `.py` file**, so it has readable diffs and agents edit it like any other code
- **Reactive**: dependent cells re-run automatically, so there is no hidden state
- The same file runs as a script, an app, or a notebook

```sh
uvx marimo edit --sandbox notebook.py    # deps stored inline
uvx marimo convert old.ipynb -o new.py   # convert from Jupyter
```

--

## Skills

| Skill | What it does |
|---|---|
| `marimo-notebook` | Writes notebooks in the correct format |
| `marimo-pair` | Works in your **live** session: same kernel, inspects variables, adds cells |
| `jupyter-to-marimo` | Converts Jupyter notebooks |
| `marimo-batch` | Prepares a notebook for scheduled runs |

Note: Demo: open a notebook, ask the agent (with marimo-pair) to plot a DataFrame, and watch the cell appear and run.

---

<!-- .slide: class="section-title" -->
# 6. Verification

An agent saying "done" proves nothing

--

## Define "correct" first

- Put the **acceptance criteria in the Beads issue** before the agent starts
- For larger projects, write an **acceptance suite** first. The agent may not change the expected outputs

```sh
uv run python tools/acceptance.py --validate
uv run python tools/acceptance.py --epic copal-6ol --require-all
```

--

## Make checking one command

In the project `AGENTS.md`:

```md
## Verify
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

The agent should never have to guess how to test.

--

## Ask for evidence, not summaries

- "Run the tests and **show me the output**"
- Bug fixes: **write a failing test first**, show it fail, then show it pass
- UI: screenshot in `herdr-web-browser`, then check the console and network
- Data and ML: **every number cites a run id**; the test split is used once

--

## Guardrails and review

- **Plugins and hooks** that block dangerous tool calls, so safety doesn't depend on the agent following instructions
- **Locked dependencies** and **CI** that runs the same Verify commands
- **Fresh subagent or a different model** reviews the diff against the acceptance criteria
- **Read the tests yourself**: check what they assert, not only that they pass

---

## Getting started

1. `brew install direnv uv beads`, then add the direnv hook
2. `~/projects/.envrc` with your keys, then `direnv allow`
3. Install opencode and copy `examples/opencode.json`
4. Install herdr, then `herdr integration install opencode`
5. Skills in `~/.agents/skills/`: `beads`, `land-the-plane`, `marimo-notebook`
6. In a project: `bd init`, `bd dolt push`, and a **Verify** section in `AGENTS.md`
7. Take one issue from `bd ready` to "land the plane"

<p class="small">Everything is in the README: github.com/NUCATS-D3/code-setup</p>
