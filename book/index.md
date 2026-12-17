---
title: My agent coding setup
---

A walkthrough of the tools I use to work with coding agents. Each chapter covers
what the tool does, why I use it, how to set it up, and a short live demo. The
[slides](slides.md) follow the chapters for the team talk.

| # | Topic | What it gives you | ~Time |
|---|---|---|---|
| 1 | [direnv](chapters/01-direnv.md) | API keys and settings that load per project directory | 5 min |
| 2 | [herdr](chapters/02-herdr.md) | One terminal workspace for many agents, on your laptop or a remote server | 10 min |
| 3 | [OpenCode](chapters/03-opencode.md) | The coding agent: models, global instructions, skills, plugins | 10 min |
| 4 | [Beads (`bd`)](chapters/04-beads.md) | An issue tracker that agents use and that lasts between sessions | 10 min |
| 5 | [marimo](chapters/05-marimo.md) | Reactive Python notebooks stored as plain `.py` files that agents can edit | 5 min |
| 6 | [MLflow](chapters/06-mlflow.md) | Experiment runs with parameters, metrics, models, and artifacts | 10 min |
| 7 | [Verification](chapters/07-verification.md) | How to check agent work before you trust it | 10 min |
| 8 | [Project template](chapters/08-template.md) | Python starter, commit checks and optional clinical guidance | 10 min |

Allow 70 minutes for the material and 15 for transitions and questions.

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
herdr (local, or over SSH with --remote) ──► one pane per agent, status in the sidebar
        │
        ▼
opencode ──► reads ~/.config/opencode/AGENTS.md, skills in ~/.agents/skills, project AGENTS.md
        │
        ├──► bd ready / bd show / bd close        (what to work on, what was done)
        ├──► marimo notebooks                      (analysis the agent can read and edit)
        ├──► MLflow runs                           (traceable experiment results)
        └──► tests, acceptance suite, review       (evidence that the work is correct)
```

## Prerequisites

macOS with Homebrew; Linux works the same way through its package manager:

```sh
brew install direnv uv beads gh node   # beads installs `bd`; node provides `npx` for skills
curl -fsSL https://opencode.ai/v2/install | bash   # OpenCode 2; the /install script without v2 installs OpenCode 1
curl -fsSL https://herdr.dev/install.sh | sh       # herdr, into ~/.local/bin
```

The two `curl` lines run a script from the internet with your
account's rights. Open each URL and read the script before you run it the
first time.

The [code-setup repository](https://github.com/NUCATS-D3/code-setup) holds the
examples this book refers to. It is private to the NUCATS-D3 GitHub
organization. Ask for access, then sign in once and clone it:

```sh
gh auth login
gh repo clone NUCATS-D3/code-setup ~/projects/code-setup
```

When you are set up, work through the [getting started checklist](getting-started.md).
