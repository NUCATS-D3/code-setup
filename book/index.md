---
title: My agent coding setup
---

A walkthrough of the tools I use to work with coding agents. Each chapter covers
what the tool does, why I use it, how to set it up, and a short live demo. The
[slides](slides.md) follow the chapters for the team talk.

| # | Topic | What it gives you | ~Time |
|---|---|---|---|
| 1 | [direnv](chapters/01-direnv.md) | API keys and settings that load per project directory | 5 min |
| 2 | [herdr](chapters/02-herdr.md) or [Orca](chapters/02-orca.md) | Reconnect to a session or give each task its own Git checkout | 10 min |
| 3 | [OpenCode](chapters/03-opencode.md) | The coding agent: models, global instructions, skills, plugins | 10 min |
| 4 | [Beads (`bd`)](chapters/04-beads.md) | An issue tracker that agents use and that lasts between sessions | 10 min |
| 5 | [marimo](chapters/05-marimo.md) | Reactive Python notebooks stored as plain `.py` files that agents can edit | 5 min |
| 6 | [MLflow](chapters/06-mlflow.md) | Experiment runs with parameters, metrics, models, and artifacts | 10 min |
| 7 | [Verification](chapters/07-verification.md) | How to check agent work before you trust it | 10 min |
| 8 | [Project template](chapters/08-template.md) | Python starter, commit checks and optional clinical guidance | 10 min |

Choose one workspace demo for part 2. Allow 70 minutes for the material and 15 for transitions and questions.

## Working with clinical data

Use synthetic examples in a coding workspace separate from clinical storage.
Give agents code, approved schemas and cleared summaries. An authorized operator
runs reviewed code where the records reside. The owner confirms the permitted
purpose, tools and access before processing. Human reviewers decide which
outputs can leave that environment. See [the clinical option](chapters/08-template.md).

## How the pieces fit together

```text
cd into a project ──► direnv loads that project's keys and endpoints
        │
        ▼
herdr ──► persistent terminals    OR    Orca ──► separate Git worktrees
        │
        ▼
opencode ──► reads ~/.config/opencode/AGENTS.md, skills in ~/.agents/skills, project AGENTS.md
        │
        ├──► bd ready / bd show / bd close        (what to work on, what was done)
        ├──► marimo notebooks                      (analysis the agent can read and edit)
        ├──► MLflow runs                           (traceable experiment results)
        └──► tests, acceptance suite, review       (evidence that the work is correct)
```

## Run the examples locally

Install Git and [uv](https://docs.astral.sh/uv/getting-started/installation/).
On macOS with Homebrew, run `brew install git uv`. From a directory where you
keep projects, clone the examples and run their offline tests.

```sh
git clone https://github.com/NUCATS-D3/code-setup.git
cd code-setup
uv sync --locked
uv run pytest -q
```

The first sync downloads dependencies. You can run the tests without signing
in to GitHub, starting a tracking server or paying for model calls.
To create a new Python project instead, go straight to
[chapter 8](chapters/08-template.md).

## Optional tools

For the full walkthrough on macOS, install the tools below. On Linux, use
your package manager or the upstream instructions. Review the two installer
scripts before running them. They execute with your account's permissions.

```sh
brew install direnv beads gh node
curl -fsSL https://opencode.ai/v2/install | bash

# Only for the herdr track
curl -fsSL https://herdr.dev/install.sh | sh
```

For the [Orca track](chapters/02-orca.md), install [Orca](https://github.com/stablyai/orca) and open the desktop app.

Beads provides `bd`, and Node provides `npx`. GitHub CLI sign-in is only
needed for steps that use your account, such as publishing a private project.
OpenCode requires a configured model provider. The Azure examples assume you
have your own deployment and permission to use it.

Choose the demos you want in the [getting started checklist](getting-started.md).

## Reusing this tutorial

You can share and adapt the original text and figures under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Will Thompson
and NUCATS D3, link to [My agent coding setup](https://github.com/NUCATS-D3/code-setup)
and the license, and say what you changed. Original code examples use MIT.
See [reuse and credits](https://github.com/NUCATS-D3/code-setup#reuse-and-credits)
for third-party notices.
