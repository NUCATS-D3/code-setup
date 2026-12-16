# My agent coding setup

A walkthrough of the tools I use to work with coding agents. Each section covers
what the tool does, why I use it, how to set it up, and a short live demo.

**Slides:** https://reimagined-adventure-9e6qq5p.pages.github.io/ (NUCATS-D3
members only). The slides are written in markdown for
[colloquium](https://github.com/natolambert/colloquium); the source is
[`slides/slides.md`](slides/slides.md). Preview them locally with
`uvx colloquium@0.3.1 serve slides/slides.md`. Pushing changes to `slides/`
rebuilds and redeploys the site.

| # | Topic | What it gives you | ~Time |
|---|---|---|---|
| 1 | direnv | API keys and settings that load per project directory | 5 min |
| 2 | herdr | One terminal workspace for many agents, on your laptop or a remote server | 10 min |
| 3 | OpenCode | The coding agent: models, global instructions, skills, plugins | 10 min |
| 4 | Beads (`bd`) | An issue tracker that agents use and that lasts between sessions | 10 min |
| 5 | marimo | Reactive Python notebooks stored as plain `.py` files that agents can edit | 5 min |
| 6 | MLflow | Experiment runs with parameters, metrics, models, and artifacts | 10 min |
| 7 | Verification | How to check agent work before you trust it | 10 min |
| 8 | Project template | A new project with all of the above, plus a PHI and secrets check on every commit | 10 min |

How the pieces fit together:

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

Prerequisites (macOS with Homebrew; Linux works the same way through its package manager):

```sh
brew install direnv uv beads gh node   # beads installs `bd`; node provides `npx` for skills
curl -fsSL https://opencode.ai/v2/install | bash   # OpenCode 2; the /install script without v2 installs OpenCode 1
curl -fsSL https://herdr.dev/install.sh | sh       # herdr, into ~/.local/bin
```

The two `curl ... | sh` lines run a script from the internet with your
account's rights. Open each URL and read the script before you run it the
first time.

This repo is private to the NUCATS-D3 GitHub organization. Ask for access,
then sign in once and clone it:

```sh
gh auth login
gh repo clone NUCATS-D3/code-setup ~/projects/code-setup
```

---

## 1. direnv: per-project environment variables

**What it does.** When you `cd` into a directory that has a `.envrc` file, direnv
exports the variables in it. When you leave the directory it removes them. You
do not have to run `source` by hand, and keys are not left in your global shell.

**Why it matters for agents.** The agent starts in your shell, so it uses
whichever key and endpoint the directory loads. Different projects can use
different Azure resources, quotas, or billing accounts without any changes to
the agent's configuration.

### Setup

1. Add the hook to `~/.zshrc` (I have it there behind a guard):

   ```sh
   if (( $+commands[direnv] )); then
     eval "$(direnv hook zsh)"
   fi
   ```

2. Keep the keys **outside every project**, readable only by you, with **one
   file per value**. Each Azure resource is a key set with its own folder:

   ```text
   ~/.config/secrets/azure/          (mode 700)
   ├── IIL/                          one folder per Azure resource
   │   ├── openai-endpoint           https://<resource>.services.ai.azure.com/openai/v1
   │   ├── openai-base-url           usually the same as openai-endpoint
   │   ├── openai-api-key            (mode 600)
   │   ├── anthropic-endpoint        https://<resource>.services.ai.azure.com/anthropic/v1
   │   └── anthropic-api-key         (mode 600)
   └── AIDA/
       └── ...the same five files
   ```

   One value per file lets direnv (below) and OpenCode (section 3) read the
   **same** key files, so each key is stored exactly once. Write the files
   without a trailing newline:

   ```sh
   mkdir -m 700 -p ~/.config/secrets/azure ~/.config/secrets/azure/IIL
   cd ~/.config/secrets/azure/IIL
   (umask 077
    printf '%s' 'https://<resource>.services.ai.azure.com/openai/v1' > openai-endpoint
    cp openai-endpoint openai-base-url
    printf '%s' 'https://<resource>.services.ai.azure.com/anthropic/v1' > anthropic-endpoint)
   ```

   Then copy the OpenAI key in the Azure portal and run:

   ```sh
   (umask 077; pbpaste | tr -d '\n' > openai-api-key)
   ```

   Copy the Anthropic key, and run this one separately (pasting both lines at
   once would write the same key twice):

   ```sh
   (umask 077; pbpaste | tr -d '\n' > anthropic-api-key)
   ```

   `use azure` (below) expects all five files. For a resource without one of
   the models, list the files that exist instead:
   `use azure IIL openai-endpoint openai-base-url openai-api-key`.

3. Install the helpers. direnv loads every file in `~/.config/direnv/lib/`
   before each `.envrc`, and `use <name>` calls the function `use_<name>`:

   ```sh
   mkdir -p ~/.config/direnv/lib
   cp examples/direnv-lib/azure.sh examples/direnv-lib/secrets.sh ~/.config/direnv/lib/
   ```

   `use azure IIL` reads `~/.config/secrets/azure/IIL/` and exports the standard
   names that scripts and SDKs expect (`AZURE_OPENAI_ENDPOINT`,
   `AZURE_OPENAI_API_KEY`, and so on) from that set only. The other set's keys
   never reach the project's environment. direnv also watches the key files, so
   a rotated key is picked up on the next prompt. Both helpers warn when a
   secrets file is readable by other users.

   Every exported key reaches every process the shell starts, including
   OpenCode, which reads its own keys from the files anyway. If a project's
   scripts need only some of them, list those files:
   `use azure IIL openai-base-url openai-api-key`.

   Other tokens (Hugging Face, Kaggle, and so on) go in a second file,
   `~/.config/secrets/tokens.env` (see
   [`examples/tokens.env.example`](examples/tokens.env.example)).
   `use secrets tokens HF_TOKEN KAGGLE_API_TOKEN` exports only the names you list.

4. In each project, the `.envrc` then names a key set instead of holding keys.
   See [`examples/envrc.example`](examples/envrc.example):

   ```sh
   # ~/projects/feinberg/copal/.envrc
   use azure AIDA
   use secrets tokens HF_TOKEN
   export MLFLOW_EXPERIMENT_NAME="copal"
   ```

5. Approve it. direnv will not load a new or changed `.envrc` until you do:

   ```sh
   direnv allow
   ```

### Layout I use

- `~/.config/secrets/azure/<SET>/` holds every Azure key, and
  `~/.config/secrets/tokens.env` every other token. They are the only files to
  edit when a key is rotated.
- `~/projects/.envrc` says `use azure IIL`, the default for everything under `~/projects`.
- A project on a different resource (for example `~/projects/feinberg/copal`)
  has its own `.envrc` with `use azure AIDA`.

direnv loads only the **nearest** `.envrc`, so a project-level file replaces the
parent instead of adding to it. To inherit the parent's variables and change
only a few, start the child file with `source_up`:

```sh
# a project that keeps the parent's settings but uses the other resource
source_up
use azure AIDA
```

### Rules

- **Never put a key in a project's `.envrc`.** Keys go in the secrets file
  (mode 600, outside any repository); `.envrc` only says which set to use. Still
  add `.envrc` to `.gitignore`.
- **One place to rotate.** When a key leaks or expires, change it in the secrets
  file. Copies in old `.envrc` files, chat logs, or servers are what make rotation
  hard.
- Agents can read files and environment variables. Give them keys you could
  revoke without much trouble, and tell them in `AGENTS.md` never to print
  secret values.

**Demo:** use [`examples/direnv-demo`](examples/direnv-demo), which holds only fake
values, so no real key appears on screen. Its folders show a parent `.envrc`, a
folder that uses the parent's, one that inherits with `source_up`, and one that
replaces it. Its README has the script; `show-env.sh` prints the values in each
folder.

---

## 2. herdr: a terminal workspace for agents

**What it does.** herdr is a persistent terminal multiplexer (similar to tmux)
built for running coding agents. It gives you workspaces, tabs, and panes, and its
sidebar shows each agent's state: working, waiting for you, or done.
Sessions keep running after you close the window, and you can reattach from
another machine.

### Basics

```sh
herdr                         # launch or attach to the default persistent session
herdr --session analysis      # a separate named session
herdr session attach analysis
herdr status                  # client/server status
herdr update                  # self-update
```

### Agent integration

herdr learns each agent's state from a small hook that you install once for each agent:

```sh
herdr integration status          # check which are installed or outdated
herdr integration install opencode
herdr integration install claude  # if you also use Claude Code
```

For OpenCode this writes `~/.config/opencode/plugins/herdr-agent-state.js`. Do
not edit it, because reinstalling overwrites it. Run `herdr integration status` after you
update herdr; the hooks fall out of date when herdr updates.

### Plugins I use

| Plugin | What it gives you |
|---|---|
| `herdr-web-browser` | A browser pane beside the agent. The agent can open, screenshot, and read console and network output for a local dev server. |
| `herdr-file-viewer` | A git-aware, read-only file viewer in a split pane |
| `vscode-herdr-cockpit` | Opens the current workspace in VS Code, Cursor, or Positron for reviewing diffs |
| `dbx` (my own) | Browse and query PostgreSQL, SQLite, and DuckDB from herdr |

Run plugin actions from the herdr command palette. For the browser, run
**"Browser: set up agents"** once so the agents know to use it.

### Remote access

The setup I recommend for heavy jobs or data that must stay on a server: run herdr
**on the server**, and attach to it from your laptop over SSH. Agents keep running
when your laptop sleeps or the VPN drops.

```sh
# One-off attach (uses your ~/.ssh/config host aliases)
herdr --remote user@server
herdr --remote aida-mlflow --session main

# Or save the machine so it appears in the sidebar
herdr machine add user@server --label aida-mlflow
herdr machine list
herdr machine status          # check without prompting for auth
herdr machine reconnect aida-mlflow
```

`herdr machine add` installs or prepares the herdr server on the remote host. Tips:

- Put the host in `~/.ssh/config` with `ControlMaster auto` / `ControlPersist 10m`
  so reconnecting is fast and you are not asked for MFA every time.
- direnv and `.envrc` files need to be set up on the server too, because agents
  there run in the server's shell.
- `--remote-keybindings local` (the default) keeps your laptop's keybindings.

### The desktop app

There is also a native Herdr app (`Herdr.app` on macOS). It runs on a separate
backend, **herdr-core**, which has its own command, `hc`, instead of the
terminal `herdr` server.

```sh
curl -fsSL https://releases.herdr.dev/app/install.sh | sh   # installs the app and herdr-core
```

To add a remote machine in the app:

1. Open the machine menu at the bottom of the sidebar (or **Settings**) and
   choose **Add machine**.
2. Pick a host from your `~/.ssh/config`, or type a target such as
   `user@server` or `user@server:2222`.
3. The machine and its workspaces appear in the sidebar. Click one to switch to it.

If the machine needs a password or MFA code, a new host key, or herdr-core
installed, the app shows a command to run in a terminal instead:

```sh
hc machine add aida-mlflow            # or user@server; --name sets the sidebar label
hc machine ls                         # should show "connected"
hc machine login aida-mlflow          # when it asks you to log in again
```

Things to know:

- **The app and terminal `herdr` keep separate machine lists.** A machine added with
  `herdr machine add` doesn't appear in the app, and vice versa.
- **Their sessions are probably separate too.** Each appears to run its own
  server, so agents started from terminal `herdr` on a server are unlikely to show
  up in the app. Pick one for each server.
- On a Linux server, agents may stop when you log out. If so, Add machine and
  **Settings → Machines** warn you and show the command that fixes it.

### Preparing a server for agents

The server needs its own copy of the tools, config, and keys, because agents there
run in the server's shell. Without sudo, everything can go in your home directory
(this assumes `~/.local/bin` is on the server's `PATH`). As on the laptop, read
each install script before piping it to a shell:

```sh
# OpenCode 2, without editing shell files; then put it on PATH
curl -fsSL https://opencode.ai/v2/install | bash -s -- --no-modify-path
ln -sf ~/.opencode/bin/opencode ~/.local/bin/opencode

# direnv as a static binary (x86_64 or ARM), plus the hook for bash.
# direnv publishes no checksums; the download comes straight from its GitHub releases.
case $(uname -m) in aarch64 | arm64) arch=arm64 ;; *) arch=amd64 ;; esac
curl -fsSL -o ~/.local/bin/direnv \
  "https://github.com/direnv/direnv/releases/latest/download/direnv.linux-$arch"
chmod +x ~/.local/bin/direnv
echo 'eval "$(direnv hook bash)"' >> ~/.bashrc
```

Then, from your laptop, copy the OpenCode config. It points to the key files
but holds no keys:

```sh
ssh <server> mkdir -p .config/opencode
scp ~/.config/opencode/opencode.json <server>:.config/opencode/
```

Finally, give the server the keys the same way as your laptop (sections 1 and
3): the key-set folder, owner-only, the helpers, and the OpenCode config that
reads the key files. Then each project's `.envrc` there only names a set
(`use azure IIL`), followed by `direnv allow`.

```sh
ssh <server> 'mkdir -p ~/.config/direnv/lib ~/.config/opencode && mkdir -m 700 -p ~/.config/secrets/azure'
scp -rp ~/.config/secrets/azure/IIL <server>:.config/secrets/azure/   # keeps modes 700/600
scp ~/.config/direnv/lib/{azure,secrets}.sh <server>:.config/direnv/lib/
scp ~/.config/opencode/opencode.json <server>:.config/opencode/
```

Copy only the key sets that the server's projects need. A shared server's admins
can read your files, so prefer separate, low-permission keys there. Check the
setup from your laptop through the app's connection:

```sh
hc exec --on <machine> 'bash -lc "opencode --version; direnv version"'
hc exec --on <machine> 'bash -lc "touch ~/.config/opencode/opencode.json; opencode run \"Reply with exactly: OK\""'
```

If OpenCode's providers read keys from the environment instead (an `env`
field), the server's background service keeps the keys it started with: after
installing or rotating keys, run `opencode service restart`, or Azure answers
"Access denied due to invalid subscription key".

**Demo:** in the Herdr app, open a workspace on the server machine, start
`opencode` in a project there, and show its status in the sidebar next to your
local agents. Close the app and reopen it: the remote agent is still running.

---

## 3. OpenCode

**What it is.** A terminal coding agent that works with many model providers. I
point it at Claude and GPT models hosted on our Azure AI Foundry resource.

### Files

```text
~/.config/opencode/
├── opencode.json        # providers, default model
├── AGENTS.md            # global instructions for every session
├── tui.jsonc            # TUI plugins
└── plugins/             # e.g. herdr-agent-state.js (installed by herdr)
~/.agents/skills/        # skills shared across agents (OpenCode, Claude Code, Codex, …)
<project>/AGENTS.md      # project instructions (CLAUDE.md can just contain "@AGENTS.md")
```

### Providers: keys from files, not the environment

OpenCode runs one **background service** per machine, and every `opencode`
you start in any project talks to it. The service keeps the environment it
started with and **ignores your terminal's environment**. I tested this: with a
fake key exported in the terminal, a call still succeeded using the service's
key. So a provider that reads its key from an environment variable (the `env`
field) gets whatever key the service happened to start with, not the project's,
and keeps a rotated key until the service restarts.

Instead, each provider reads its key file from section 1 with `{file:...}`, and
each Azure resource is its own provider. See
[`examples/opencode.json`](examples/opencode.json):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "model": "azure-claude/claude-opus-5-5",
  "providers": {
    "azure-claude": {
      "name": "Claude on Azure (IIL)",
      "canonical": "anthropic",
      "package": "@opencode/ai/providers/anthropic",
      "settings": {
        "baseURL": "https://<iil-resource>.services.ai.azure.com/anthropic/v1",
        "apiKey": "{file:~/.config/secrets/azure/IIL/anthropic-api-key}"
      },
      "models": { "claude-opus-5-5": { "name": "Claude Opus 5.5" } }
    },
    "azure-claude-aida": {
      "name": "Claude on Azure (AIDA)",
      "canonical": "anthropic",
      "package": "@opencode/ai/providers/anthropic",
      "settings": {
        "baseURL": "https://<aida-resource>.services.ai.azure.com/anthropic/v1",
        "apiKey": "{file:~/.config/secrets/azure/AIDA/anthropic-api-key}"
      },
      "models": { "claude-opus-5-5": { "name": "Claude Opus 5.5" } }
    }
  }
}
```

The `azure-openai` and `azure-openai-aida` providers follow the same pattern
with `openai-api-key`. A provider's model names must match the **deployment**
names on that resource; list them with
`curl -H "api-key: $AZURE_OPENAI_API_KEY" "${AZURE_OPENAI_ENDPOINT%/openai/v1}/openai/deployments?api-version=2023-03-15-preview"`
(keep this old `api-version`: newer ones no longer have this endpoint).

A project picks its resource by picking a model, in its own `opencode.json`:

```json
{ "$schema": "https://opencode.ai/config.json", "model": "azure-claude-aida/claude-opus-5-5" }
```

Or choose per session with `/models`, or per run with
`opencode run -m azure-openai-aida/gpt-6.1-sol "..."`. The project's
`use azure` line still sets the keys for its scripts and SDKs (section 1).

### Rotate an Azure key

1. Regenerate the inactive key in Azure, and write it to the set's key file,
   for example `~/.config/secrets/azure/IIL/openai-api-key`. direnv projects
   pick it up on the next prompt; no `.envrc` needs editing. Keep the old key
   active while you verify the switch.
2. OpenCode reads `{file:...}` values when it loads its config, so make it
   reload, then check each provider on that resource. Each should reply `OK`.

   ```sh
   touch ~/.config/opencode/opencode.json      # the service reloads on change
   opencode run --archived -m azure-openai/gpt-6.2-sol 'Reply with exactly OK.'
   opencode run --archived -m azure-claude/claude-opus-5-5 'Reply with exactly OK.'
   ```

   I tested this both ways: with a fake key in the file, the call fails only
   after the config reloads, and the restored key works after the next reload.
3. Start a fresh OpenCode session in the project and send a short prompt.
   Once every tool works, regenerate the old key in Azure.

### Instructions: AGENTS.md

- **Global** (`~/.config/opencode/AGENTS.md`): applies everywhere. Keep it short.
  Mine mostly tells the agent which tools to use, for example "use herdr-web-browser
  for previews".
- **Project** (`AGENTS.md` at the repo root): an operating manual for agents.
  Good ones say what the project is, how to run and test it, the rules that
  must not be broken (for example "never read PHI datasets"), and where things live.
  See `~/projects/feinberg/lapidary/AGENTS.md` for a full example.

### Skills

A skill is a folder with a `SKILL.md`. Its frontmatter `description` tells the agent when
to load it. The agent loads the full instructions only when they are relevant, so
having many skills costs little context. Mine are in `~/.agents/skills/`:

| Skill | Use |
|---|---|
| `beads` | How to use `bd` for task tracking (section 4) |
| `land-the-plane` | Say "land the plane": finish, verify, commit, push, sync beads |
| `clean-code` | Find dead code and real defects without changing behavior |
| `marimo-notebook`, `marimo-pair`, `jupyter-to-marimo`, … | marimo work (section 5) |
| `omop-query` | SQL against OMOP CDM databases |
| `writing-for-humans` | Style guide for write-ups |
| `find-skills` | Find and install more skills |

### Handy habits

- Use **subagents** for parallel or exploratory work, so the main session's context
  stays clean.
- Use **worktrees** when two agents need to edit the same repo at the same time.
- Use **project plugins** as guardrails. For example, lapidary's
  `.opencode/plugins/lapidary-guard.js` blocks reads of sensitive paths before any
  tool call runs.

**Demo:** `cd` into a project and run `opencode`; ask it to "explain this repo"; show
a skill being loaded; show `/models`.

---

## 4. Beads (`bd`): issue tracking agents can use

**Why.** Agents forget everything between sessions, and TODO lists in chat are
lost. Beads is an issue tracker with dependencies that both you and the agent
use through a CLI. It holds the project's plan and the record of what was done.

Where the data lives: issues are in a local [Dolt](https://www.dolthub.com/)
database (a SQL database with git-style version control) under `.beads/`, which
is gitignored. They sync through your normal git remote, but on a separate ref,
`refs/dolt/data`, so issue updates never show up as code commits. Only the
config, hooks, and README in `.beads/` are committed.

### Setup in a repo

```sh
cd my-project
bd init         # see below for what this writes
bd doctor       # health check
```

`bd init` (v1.4.0) does more than create the database. It also:

- writes `AGENTS.md` and `CLAUDE.md` with Beads instructions, plus a project
  copy of the `beads` skill in `.agents/skills/beads/`;
- installs hooks for Claude Code, Codex, and Cursor, and git hooks in `.beads/hooks/`;
- **makes a git commit** of all of the above.

The git hooks keep anything you add outside the `BEGIN/END BEADS INTEGRATION`
markers, so they are a convenient place for project checks. This repo's
`.beads/hooks/pre-push` runs the offline suite (`uv run pytest -q`) and aborts
the push if it fails; `git push --no-verify` skips it.

Use `--skip-agents` or `--skip-hooks` if you don't want those files. OpenCode
reads the generated `AGENTS.md`, so `bd setup opencode` is only needed in a repo
that was initialized with `--skip-agents`.

### Sharing issues with the team

```sh
bd dolt push --yes   # first push only: publish the issue history to the git origin
git push             # the first push commits sync.remote to .beads/config.yaml
```

The first time, `bd dolt push` without `--yes` refuses: it asks for consent
before publishing the whole issue history to the remote it derived from `origin`.
Adopting the remote commits `sync.remote` to `.beads/config.yaml`, which is why
a `git push` follows. After that, plain `bd dolt push` (or `bd sync`) works.
Teammates then set up with:

```sh
git clone https://github.com/NUCATS-D3/<repo>.git && cd <repo>
bd bootstrap    # clones the issue database from refs/dolt/data
```

`.beads/issues.jsonl` is not part of syncing. It is an optional export for
viewers and is off by default.

> **GitHub email privacy.** If your GitHub account blocks pushes that expose your
> email, `bd dolt push` fails with `GH007`, because Dolt writes commits with your
> **global** git email. Setting the email in a single repo is not enough. Fix it with
> `git config --global user.email <id>+<login>@users.noreply.github.com`
> (find the address at github.com/settings/emails).

### Daily workflow

```sh
bd ready                          # unblocked work, highest priority first
bd show copal-6ol                 # full details + acceptance criteria
bd update copal-6ol --claim       # assign to you + in_progress, atomically
bd create "Handle empty input" -t bug -p 1
bd dep add <issue> --blocked-by <blocker>
bd close copal-6ol --reason "Done; tests in tests/test_x.py"
bd sync                           # pull, check for conflicts, push the issue database
```

For agents: `bd prime` prints compact workflow context at the start of a session.

### How I use it

- I write **epics** with clear acceptance criteria. Agents pick up `bd ready`
  work, file follow-up issues for anything out of scope, and close issues with a
  reason that points to evidence (a test or a commit).
- At the end of a session: "land the plane". The agent verifies, commits,
  pushes, and runs `bd sync`, so the next session (or a teammate) can start from `bd ready`.
- Human decisions stay as open issues. Agents must not mark them resolved.

**Demo:** use [`examples/beads-demo`](examples/beads-demo). `setup.sh` builds a
throwaway repo with a small dependency chain, so you can claim, close, and add
issues live without touching a real project's tracker.

---

## 5. marimo notebooks

**Why marimo instead of Jupyter for agent work.**

- A notebook is a **plain `.py` file**, so you get readable diffs and code review, and an
  agent can edit it like any other code.
- It is **reactive**: change a cell and every dependent cell re-runs, so there is no
  hidden state from running cells out of order.
- The same file runs as a script (`python nb.py`) or as an app (`marimo run`).

### Usage

```sh
uvx marimo edit --sandbox notebook.py   # dependencies are stored inline in the file
uv add marimo && uv run marimo edit     # or as a project dependency
uvx marimo convert old.ipynb -o new.py  # from Jupyter
```

### Skills that help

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

Keep the browser tab open (the agent joins that session), then ask the agent:
*"Use marimo-pair to add a line chart of monthly visits per clinic, coloured by
clinic, below the table."* The cell appears and runs in your tab; change the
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

---

## 6. MLflow: experiment tracking

**What it does.** [MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/)
records an experiment's parameters, metrics, models, and artifacts. Each run has
an ID that you can cite in a Beads issue or an agent's report. Its UI lets you
compare runs instead of copying numbers from terminal output.

**How it fits.** direnv selects the tracking server and experiment. Python code
in a script or marimo notebook logs the run. The agent can inspect results
through the MLflow Python client, and Beads holds the task and acceptance
criteria. MLflow holds the evidence from the experiment.

### Start a local tracking server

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
```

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

### Log and compare two runs

[`examples/mlflow_tracking.py`](examples/mlflow_tracking.py) uses the public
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

### Let the agent inspect evidence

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

---

## 7. Verification testing for agent coding

The main rule: **an agent saying "done" proves nothing.** Agents are fluent and
confident, and they sometimes report tests they never ran, or tests that cannot
fail. My setup is built so that I check evidence, not claims.

### 1. Define "correct" before the code exists

- Write the **acceptance criteria in the Beads issue** before handing it to the agent.
- For larger projects, write an **acceptance suite** first. In copal,
  `acceptance/` contains fixtures with independently specified expected outputs,
  a `requirements.json` that maps requirements to scenarios, and a runner that
  reports PASS / FAIL / PENDING for each epic:

  ```sh
  uv run --no-sync python tools/acceptance.py --validate
  uv run --no-sync python tools/acceptance.py --epic copal-6ol --require-all
  ```

  The agent implements the code until these pass. It must not change the
  expected outputs.

### 2. Make the checks one command, and put it in AGENTS.md

The agent should never have to guess how to test. In the project AGENTS.md:

```md
## Verify
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run python tools/acceptance.py --require-all
```

### 3. Ask for evidence, not summaries

- "Run the tests and show me the output", not "did the tests pass?".
- For a bug fix: **write a failing test first**, show that it fails, then fix the bug
  and show that it passes. A test that never failed may not test anything.
- For UI work: the agent opens the page in `herdr-web-browser`, takes a screenshot,
  and checks the console and network for errors.
- For data or ML work: every reported metric must cite an MLflow run ID
  (section 6), and the test split is used once.

### Worked example: let an eval set guide LLM coding

This repo includes a small demo in
[`src/code_setup/medeval`](src/code_setup/medeval). An LLM extracts each
medication's name, dose, and frequency from short clinical notes. The 24 notes
in `data/medications_v1.jsonl` are **synthetic**, and each one has a gold label:
16 are in the dev split and 8 in the test split.

| Piece | What it does |
|---|---|
| `normalize.py` | Canonical forms, so `500mg twice a day` equals `500 mg BID` |
| `scoring.py` | Matches medications by name; reports name and strict (name + dose + frequency) precision, recall, and F1, plus a typed error list |
| `extractors.py` | An offline rule-based baseline and an LLM extractor with versioned prompts (`v1`, `v2`) |
| `run.py` | Runs an extractor and logs one MLflow run: parameters, metrics, git commit, Beads issue, prompt, every prediction, and every error |
| `cli.py` | `code-setup eval` and `code-setup compare` |

The tests are in two groups:

```sh
uv run pytest -q          # offline, about 2 s: normalizer, scorer, parser, MLflow logging, CLI
MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q   # real model: known hard cases and a dev quality gate (strict F1 ≥ 0.9)
```

With the MLflow server from section 6 running and `.envrc` loaded:

```sh
export BEADS_ISSUE_ID=<issue>            # tags each run with the task
uv run code-setup eval --extractor baseline
uv run code-setup eval --prompt v1       # the LLM, first prompt
uv run code-setup compare <run-a> <run-b>
```

`eval` prints the run ID, the headline metrics, and the examples that were not
exactly right. The test split needs `--split test --final`, so nobody tunes on it
by accident.

**What happened when I built it.** I ran each step below, and the numbers are
from my local MLflow server.

1. **Baseline.** The rule-based extractor scored strict F1 **0.848**. It failed
   where a word list can't help: a discontinued drug, a brand name, a changed
   dose, and a family member's medication.
2. **LLM with prompt v1.** Strict F1 was **0.824**, worse than the baseline. I
   read its predictions from MLflow with
   `mlflow.artifacts.load_dict("runs:/<id>/predictions.json")`. There were two causes:
   the prompt never said *the patient's current* medications (so it listed a
   discontinued drug and the mother's insulin), and it returned `Tylenol` and
   `Albuterol inhaler` where the labels use generic ingredient names.
3. **Failing tests first.** I added one `llm` test for each of those four cases.
   All of them, and the dev gate, failed against v1.
4. **Fix the specification, not the scorer.** Prompt `v2` states the labelling
   rules in general terms. I did not edit the scorer to accept "albuterol
   inhaler", and I kept `v1` so the two runs stay comparable.
5. **Verify.** All `llm` tests passed. Two v2 runs from the committed code
   both scored strict F1 **1.000**. `code-setup compare` listed the four
   examples as `fixed` and none as broken.
6. **Final test run.** I ran `code-setup eval --split test --final` once, with
   prompt v2 frozen and the code at a clean commit (`e0811ec`). Strict F1 was
   **1.000**, and all 8 test examples were exactly right (MLflow run
   `ec4d3c10aa294f2088b104728f3ca21c`). So v2 held up on notes it was not tuned
   on. Eight synthetic notes are still a small sample: this shows the rules
   generalise to similar notes, not that the extractor is ready for real ones.
   Nothing changes after this run; a new prompt would need new held-out data.

| Run | Prompt | strict F1 | Exact examples | MLflow run ID |
|---|---|---|---|---|
| baseline | rules | 0.848 | 12 / 16 | `b432ceb4`, `ccb0b508` |
| llm-v1 | v1 | 0.824 | 12 / 16 | `29203187` |
| llm-v2 (two runs) | v2 | 1.000 | 16 / 16 | `15a34442`, `f06bbdf4` |
| **test-final-v2** (test split) | v2 | **1.000** | **8 / 8** | `ec4d3c10` |

Sixteen dev examples are not much evidence, and a perfect dev score after tuning
on dev can mean overfitting. That is why the test split is run only once, with
v2 frozen (step 6).

**What to ask the agent.** "Run the dev eval, read the errors from the MLflow
run, write a failing test for each class of error, fix the prompt or extractor,
and show me `code-setup compare` for the before and after runs. Cite both run
IDs in the issue." The project's [`AGENTS.md`](AGENTS.md) holds the rules that
keep this honest: dev split only, no loosening the scorer, and never lower the gate.

### 4. Guardrails that do not depend on the agent following rules

- **Project plugins or hooks** that block dangerous tool calls (lapidary's path guard).
- **A pre-commit check for PHI and secrets.** Projects created from the template
  (section 8) block commits with likely SSNs, MRNs, dates of birth, phone numbers,
  patient emails, API keys, and data files such as `.csv` or `.parquet`, and CI
  repeats the check because `--no-verify` skips local hooks. Findings show the
  file and line, never the matched text, so the check does not copy PHI into an
  agent's log. Patterns cannot catch names or free text: it is a guardrail, not
  de-identification.
- **Permission rules for secrets.** OpenCode asks before reading `*.env` files by
  default, but not `.envrc`. Add deny rules to `~/.config/opencode/opencode.json`:

  ```jsonc
  "permissions": [
    { "action": "read",  "resource": "*.envrc",        "effect": "deny" },
    { "action": "read",  "resource": "*envrc.example", "effect": "allow" },
    { "action": "read",  "resource": "~/.config/secrets/*",  "effect": "deny" },
    { "action": "read",  "resource": "~/.config/secrets/**", "effect": "deny" },
    { "action": "shell", "resource": "*.config/secrets*",    "effect": "deny" },
    { "action": "shell", "resource": "cat *.envrc*",   "effect": "deny" },
    { "action": "shell", "resource": "printenv *",     "effect": "deny" },
    { "action": "shell", "resource": "env",            "effect": "deny" },
    { "action": "shell", "resource": "security find-generic-password *", "effect": "deny" }
  ]
  ```

  The read rules are reliable; I checked that the agent can no longer read even
  a non-secret endpoint file under `~/.config/secrets/`. OpenCode's default rule
  only covers `*.env` names, and the key files have no extension, so the
  explicit rules matter. The shell rule blocks any command that names the
  secrets folder, including your own setup commands run through the agent, so
  run those in your terminal. Shell rules only catch the commands they
  name, so also keep keys in the secrets folder (section 1), not in `.envrc` itself, and tell
  agents in `AGENTS.md` to check secrets by name only. The agent's shell still
  inherits your environment, so for real isolation give agents a separate,
  low-permission key.
- **Locked dependencies** (`uv sync --locked`) so "works on my machine" also means
  it works in CI.
- **CI** runs the same verification commands on every push.

### 5. Independent review

- Start a **fresh subagent** (or a different model) to review the diff against
  the acceptance criteria. It has none of the original agent's assumptions.
- The `clean-code` skill does a review of the whole codebase and files its findings as Beads issues.
- Read the diff yourself before merging, especially the tests: check what they
  assert, not only that they pass.

### 6. Close the loop

"Land the plane" re-runs the checks and closes issues only with evidence. It
files follow-up work and leaves a handoff that the next session can start from with
`bd ready`.

---

## 8. Starting a project from the template

Sections 1 to 7 set up your **machine** once. Each new **project** needs its own
pieces too: an `.envrc` that names a key set, an OpenCode model, an `AGENTS.md`
with Verify commands and rules, tests, CI, Beads, and a guard against committing
patient data. The private repository
[NUCATS-D3/agent-project-template](https://github.com/NUCATS-D3/agent-project-template)
packages them as a [Copier](https://copier.readthedocs.io/) template, so a new
project starts with all of them in place.

### Create a project

You need the machine setup from sections 1 to 7 (at least uv, Beads, direnv,
and the key files) and `gh auth login`, because the template is private.

```sh
cd ~/projects
uvx copier copy --trust gh:NUCATS-D3/agent-project-template cohort-notes
```

Copier asks a few questions. Press Enter to accept a default.

| Question | What it controls | Example |
|---|---|---|
| Project name | Folder, package (`cohort_notes`), and Beads issue prefix; lowercase and hyphens | `cohort-notes` |
| Description | First line of the README and `AGENTS.md` | `Cohort selection from clinical notes` |
| Your name, email | `pyproject.toml` author; a GitHub noreply email avoids push errors | |
| Python version | `requires-python` and `.python-version` | `3.12` |
| Azure key set | `use azure <SET>` in `.envrc`, and the model in `opencode.json` | `AIDA` |
| Other tokens | `use secrets tokens ...` in `.envrc`; list only what the project needs | `HF_TOKEN` |
| MLflow experiment | `MLFLOW_EXPERIMENT_NAME` in `.envrc` | `cohort-notes` |
| marimo notebook | Adds `notebooks/explore.py`, which logs to MLflow on a button press | yes |

`--trust` lets Copier run the setup steps after writing the files. Each step that
needs a missing tool prints what to run later instead of failing:

1. `git init`, `uv lock`, and the pre-commit check (installed before the first
   commit, so even that commit is scanned)
2. a first commit, "Create project from agent-project-template"
3. `bd init`, which adds its own commit with the Beads files and appends its
   section to `AGENTS.md`
4. the check again, now in Beads' hook folder, and `direnv allow`

### What you get

```text
cohort-notes/
├── .envrc / .envrc.example   use azure AIDA, use secrets tokens HF_TOKEN, MLflow settings; no keys
├── opencode.json             {"model": "azure-claude-aida/claude-opus-5-5"}
├── AGENTS.md, CLAUDE.md      Verify commands and rules for agents, plus Beads' section
├── pyproject.toml, uv.lock   uv project; pytest skips tests marked llm unless you pass -m llm
├── src/cohort_notes/         your package
├── tests/                    a smoke test, and a pattern for a real-model quality gate
├── notebooks/explore.py      optional marimo starter
├── scripts/                  check_sensitive.py and install-hooks.sh (the PHI check)
├── .sensitive-allow          exceptions for the check, for synthetic data only
├── .agents/skills/           land-the-plane (also linked from .claude/skills) and beads
├── .beads/                   the issue tracker
└── .github/workflows/        the PHI check on every file, then the offline tests
```

### First steps

```sh
cd cohort-notes
uv run pytest -q                                # 1 passed
bd create "Load the synthetic cohort" -t task   # the first issue
opencode                                        # uses the AIDA model from opencode.json
```

`AGENTS.md` is a starting point: add what the project is, its data rules, and
where things live, as section 3 describes.

### Publish it

```sh
gh repo create NUCATS-D3/cohort-notes --private --source . --push
bd dolt push --yes   # first time only: publish the issue history (section 4)
git push             # pushes the sync.remote commit that bd just made
```

### Teammates joining

A clone has the code and the hook scripts, but not the local setup. Each
teammate, after their own machine setup:

```sh
gh repo clone NUCATS-D3/cohort-notes && cd cohort-notes
cp .envrc.example .envrc && direnv allow   # names the key set; no keys
sh scripts/install-hooks.sh                # Beads' hooks plus the PHI check
bd bootstrap                               # the issue database from GitHub
uv sync && uv run pytest -q
```

In a clone, `install-hooks.sh` installs Beads' hooks and the check into
`.git/hooks`; the order of the last three commands doesn't matter. Skipping
`install-hooks.sh` leaves the clone without the local check, and CI then catches
problems only after the push.

### When the PHI check blocks a commit

Every commit runs `scripts/check_sensitive.py` on the staged files. This is what
a teammate sees after staging a CSV extract and notes that mention a date of
birth (synthetic values):

```text
Possible PHI, secrets, or data files (matched text not shown):
  data/cohort.csv: data-file (.csv files may hold patient data or credentials)
  notes.md:3: date-of-birth

Commit blocked. Remove the data, or if it is synthetic, add the path to
.sensitive-allow or mark the line 'sensitive-scan: allow'. Do not bypass
this check for real patient data.
```

It reports the file, line, and rule, never the value, so a finding does not
copy PHI into your terminal history or an agent's log. It looks for SSNs,
medical record numbers, dates of birth, US phone numbers, emails outside allowed
domains, API keys and private keys, and data files (`.csv`, `.parquet`,
`.xlsx`, databases, DICOM, HL7, `.env`, and anything over 5 MB). If
[gitleaks](https://github.com/gitleaks/gitleaks) is installed
(`brew install gitleaks`), its secret rules run too, with values redacted.

What to do:

- **Real data:** unstage it (`git restore --staged <file>`), and keep it where
  the data is supposed to live, outside the repository.
- **Synthetic test data:** add `path tests/fixtures/synthetic/*` to
  `.sensitive-allow`, or end the line with `# sensitive-scan: allow`.
- **Staff emails:** add `email-domain <domain>` to `.sensitive-allow`
  (`northwestern.edu` is there already).
- **Never** `git commit --no-verify` to get past it. CI runs the same check on
  every file anyway (`python3 scripts/check_sensitive.py --all`), and the
  project's `AGENTS.md` tells agents to stop and ask instead.

Patterns cannot recognise patient names or free-text clinical details, so the
check is a guardrail, not de-identification. Treat a clean result as "nothing
obvious", not "no PHI".

### Keep a project up to date

When the template improves (a new rule in the check, a better `AGENTS.md`):

```sh
git status                  # Copier needs a clean working tree
uvx copier update --trust   # merges the new template version into the project
git diff                    # review, resolve any conflict markers, then commit
```

Where both you and the template changed the same lines, Copier leaves git
conflict markers. `bd init` appends to `.gitignore` and `AGENTS.md`, so those
two files are the usual places.

**Demo:** create a project with the AIDA key set, show the questions and the
setup steps, run `uv run pytest -q`, and open `opencode` to show the AIDA model.
Then stage a synthetic CSV and commit: the check blocks it without showing the
contents. Finish with `bd create` for a first issue.

## Getting started checklist

- [ ] Install the prerequisites (top of this README), get access to the repo, `gh auth login`, and clone it; add the direnv hook to `~/.zshrc`
- [ ] Put your Azure keys in `~/.config/secrets/azure/<SET>/` (one file per value) and other tokens in `~/.config/secrets/tokens.env` (all mode 600), install `examples/direnv-lib/*.sh` in `~/.config/direnv/lib/`, and add `use azure <SET>` and `use secrets tokens ...` to `~/projects/.envrc`; run `direnv allow`
- [ ] Install opencode (prerequisites); copy [`examples/opencode.json`](examples/opencode.json) to `~/.config/opencode/`, change the resource URLs and model names to your deployments, and add the secrets deny rules (section 7). Its providers already read the key files with `{file:...}` (section 3)
- [ ] Install herdr (prerequisites); run `herdr integration install opencode`
- [ ] Install skills into `~/.agents/skills/`: copy this repo's `.agents/skills/beads` and `.agents/skills/land-the-plane`, and run `npx skills add marimo-team/skills --skill marimo-notebook -g` and `npx skills add marimo-team/marimo-pair --skill marimo-pair -g` (section 5's demo needs `marimo-pair`)
- [ ] Create a project from the template (section 8): `uvx copier copy --trust gh:NUCATS-D3/agent-project-template <name>`, then publish it with `gh repo create`, `bd dolt push --yes`, and `git push`. For an existing project, run `bd init` and add a **Verify** section to its `AGENTS.md` instead
- [ ] Start the local MLflow server (section 6), set the tracking URI, and run `examples/mlflow_tracking.py`
- [ ] Try one issue from start to finish: `bd ready`, agent implements, show the test output, "land the plane"
