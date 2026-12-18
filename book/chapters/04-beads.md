---
title: '4. Beads (`bd`): issue tracking agents can use'
---

**Why.** Agents forget everything between sessions, and TODO lists in chat are
lost. Beads is an issue tracker with dependencies that both you and the agent
use through a CLI. It holds the project's plan and the record of what was done.

Where the data lives: issues are in a local [Dolt](https://www.dolthub.com/)
database (a SQL database with git-style version control) under `.beads/`, which
is gitignored. They sync through your normal git remote, but on a separate ref,
`refs/dolt/data`, so issue updates never show up as code commits. Only the
config, hooks, and README in `.beads/` are committed.

## Setup in a repo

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

## Sharing issues with the team

```sh
bd dolt push --yes   # first push only: publish the issue history to the git origin
git push             # the first push commits sync.remote to .beads/config.yaml
```

The first time, `bd dolt push` without `--yes` refuses: it asks for consent
before publishing the whole issue history to the remote it derived from `origin`.
Adopting the remote commits `sync.remote` to `.beads/config.yaml`, which is why
a `git push` follows. After that, plain `bd dolt push` (or `bd sync`) works.
Teammates with access can clone the project. Replace `OWNER` and `REPO` with the GitHub owner and repository name.

```sh
git clone https://github.com/OWNER/REPO.git && cd REPO
bd bootstrap    # clones the issue database from refs/dolt/data
git config core.hooksPath .beads/hooks   # turn on the repo's git hooks
```

`bd bootstrap` does not turn the hooks on, and `bd hooks install` writes
Beads' stock hooks to `.git/hooks` instead of the repository's own (checked
with bd 1.4.0), so a project check such as the pre-push tests below would not
run. Pointing `core.hooksPath` at `.beads/hooks` uses the committed hooks.

`.beads/issues.jsonl` is not part of syncing. It is an optional export for
viewers and is off by default.

> **GitHub email privacy.** If your GitHub account blocks pushes that expose your
> email, `bd dolt push` fails with `GH007`, because Dolt writes commits with your
> **global** git email. Setting the email in a single repo is not enough. Fix it with
> `git config --global user.email <id>+<login>@users.noreply.github.com`
> (find the address at github.com/settings/emails).

## Daily workflow

```sh
bd ready                          # unblocked work, highest priority first
bd show demo-1.1                  # full details + acceptance criteria
bd update demo-1.1 --claim        # assign to you + in_progress, atomically
bd create "Handle empty input" -t bug -p 1
bd dep add <issue> --blocked-by <blocker>
bd close demo-1.1 --reason "Done; tests in tests/test_x.py"
bd sync                           # pull, check for conflicts, push the issue database
```

For agents: `bd prime` prints compact workflow context at the start of a session.

## Explore issues with Beads Viewer

Use [Beads Viewer](https://github.com/Dicklesworthstone/beads_viewer) (`bv`)
to see which tasks are ready and what a blocker is holding up. It is an
optional terminal app. Install it once with Homebrew on macOS or Linux.

```sh
brew install beads_viewer
bv --version
```

For other platforms, see the [installation guide](https://github.com/Dicklesworthstone/beads_viewer#installation).
From the root of a project where you've run `bd init` or `bd bootstrap`, run
`bv` in your terminal. Try these keys from the issue list.

| Key | Action |
|---|---|
| `j` / `k` | Move down or up |
| `Enter` | Read the selected issue |
| `r` | Filter to ready work |
| `b` | Open the board grouped by status |
| `g` | Explore the dependency graph |
| `?` | Show shortcuts for the current view |
| `Esc` | Go back or clear the filter |
| `q` | Quit from the list |

**Try it in the [demo project](https://github.com/NUCATS-D3/code-setup/tree/main/examples/beads-demo).**
Press `g` to see why the monthly chart (`demo-1.2`) waits for the data
loader (`demo-1.1`). Press `Esc`, then `r`. After you close the loader with
`bd` in the demo, reopen `bv` and press `r` again. The chart is now ready.

**Keep the snapshot local.** With `bv` 0.30.0 and `bd` 1.4.0, the viewer
automatically refreshes `.beads/issues.jsonl` from Dolt when it opens.
The file can contain issue text. If it appears in `git status` as untracked,
exclude it in this clone by running the following command once.

```sh
printf '\n/.beads/issues.jsonl\n' >> "$(git rev-parse --git-path info/exclude)"
```

If the view is stale, run `bd export -o .beads/issues.jsonl` in another
terminal in the same project, then press `Ctrl-R` in the viewer.
Continue using `bd` to update and sync issues.

For scripts and coding agents, use the JSON commands so the terminal
doesn't wait for keyboard input.

```sh
bv --robot-next            # one suggested issue
bv --robot-triage --brief  # ranked suggestions and blockers
```

Check the suggestion with `bd show <id>` before claiming it. A ready issue
can still require a human decision.

## How I use it

- I write **epics** with clear acceptance criteria. Agents pick up `bd ready`
  work, file follow-up issues for anything out of scope, and close issues with a
  reason that points to evidence (a test or a commit).
- At the end of a session: "land the plane". The agent verifies, commits,
  pushes, and runs `bd sync`, so the next session (or a teammate) can start from `bd ready`.
- Human decisions stay as open issues. Agents must not mark them resolved.

**Demo:** use [`examples/beads-demo`](https://github.com/NUCATS-D3/code-setup/tree/main/examples/beads-demo). `setup.sh` builds a
throwaway repo with a small dependency chain, so you can claim, close, and add
issues live without touching a real project's tracker.
