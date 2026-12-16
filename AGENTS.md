# Agent Instructions

This project uses **bd** (beads) for issue tracking. Run `bd prime` for full workflow context.

## Verify

```sh
uv sync --locked
uv run pytest -q              # offline: unit tests and the baseline eval run
MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q   # real model: hard cases + dev quality gate
```

Run the offline suite after every change. Run the `llm` suite after changing
prompts, parsing, or the model; it needs `AZURE_OPENAI_*` from `.envrc`, and
`MEDEVAL_RUN_PAID=1` as a prefix to that one command because it costs money. Never
put it in `.envrc`, a shell profile, or the environment OpenCode starts in, or the
agent roles inherit it.

## Eval demo rules (`src/code_setup/medeval`)

- The notes in `data/medications_v1.jsonl` are synthetic. Do not add real patient text.
- Iterate on the **dev** split. Use `--split test --final` only for an agreed final
  evaluation, with the configuration frozen.
- Fix extraction errors in the prompt or extractor, not by loosening the scorer
  or editing gold labels. Change a label only when it contradicts the labelling
  rules, and say so in the issue.
- Add a new prompt version instead of editing an old one, so runs stay comparable.
- Cite MLflow run IDs for every metric you report. Never lower `MIN_STRICT_F1`.

## Agent roles

The `tester` and `reviewer` subagents are defined in `.opencode/agents/`.

| Role | Who | Can |
|---|---|---|
| Developer | the main session (`build`) | edit code and tests, run every check, commit |
| Tester | `tester` subagent | read the repo, edit only `tests/`, run `git status`/`diff`/`log`, `bd show`, the offline suite |
| Reviewer | `reviewer` subagent | read the repo, run `git status`/`diff`/`log`/`show`, `bd show`/`list`, the offline suite; no edit tool |
| Integration | the developer, through the `land-the-plane` skill | commit, push, `bd dolt push` after the gates below |

The agent files set no model, so each role uses the session's model. To choose one
per role, add an `agents` entry; it merges with the agent file and keeps its
permissions. Put it in `.opencode/opencode.json` (git-ignored, just for you), or in
a committed `opencode.json` at the root for a team default, which the personal file
overrides:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "agents": {
    "reviewer": { "model": "azure-openai/gpt-6.2-sol" },
    "tester": { "model": "azure-claude/claude-opus-5-5" }
  }
}
```

Check the result with `opencode debug agents`. A review is more independent when
the reviewer uses a different model family from the one that wrote the change.

Each subagent starts from "deny everything" and is allowed only the tools and
commands above. Its tools can't leave the repository, read `.envrc` or `.env`
files, fetch web pages, or start other agents. Neither role has the grep tool:
OpenCode checks grep against the search pattern, not the file, so it would read
the files the read rules deny. Shell commands that name a `.env*` file or use
`--no-index` are denied too. These limits are best effort:
running pytest executes the repository's code with your user's rights and
environment, including the Azure keys `.envrc` loads, and a list of denied pytest
options can't cover every way around them. The paid `llm` tests skip themselves
unless `MEDEVAL_RUN_PAID=1` is set (checked in `tests/test_llm_eval.py`, and
tested in `tests/test_paid_guard.py`), and the subagents are denied any command
that names it (a `MEDEVAL_RUN_PAID=0 uv run pytest ...` prefix is caught; checked
on Dec 16 2026) or uses `export`, and any pytest command that mentions `llm` or
disables a plugin (`no:`). The tester, which can edit `tests/`, is told never to
set the variable, change that check, or call the real model. The steps below are
workflow rules that nothing enforces.

For a bug or a behaviour change in `src/`:

1. Ask the agent to have the `tester` subagent write the tests from the issue
   first, and show them failing.
2. Make the change until the offline suite (and the `llm` suite, when it applies) passes.
3. Before landing, ask the agent to run the `reviewer` subagent on the changes. Fix
   every blocking finding, or record in the issue why it is not a problem, then
   review again. File non-blocking findings as issues.

Docs-only and config-only changes may skip steps 1 and 3. Neither subagent may run
the paid `llm` suite; the developer runs it.

> **Architecture in one line:** Issues live in a local Dolt database
> (`.beads/dolt/`); cross-machine sync uses `bd dolt push/pull` (a
> git-compatible protocol), stored under `refs/dolt/data` on your git
> remote — separate from `refs/heads/*` where your code lives.
> `.beads/issues.jsonl` is a passive export, not the wire protocol.
>
> See [sync-concepts](https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md)
> for the one-screen overview and anti-patterns (don't treat JSONL as the
> source of truth; don't `bd import` during normal operation; don't
> reach for third-party Dolt hosting before trying the default).

## Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work atomically
bd close <id>         # Complete work
bd dolt push          # Push beads data to remote
```

## Non-Interactive Shell Commands

**ALWAYS use non-interactive flags** with file operations to avoid hanging on confirmation prompts.

Shell commands like `cp`, `mv`, and `rm` may be aliased to include `-i` (interactive) mode on some systems, causing the agent to hang indefinitely waiting for y/n input.

**Use these forms instead:**
```bash
# Force overwrite without prompting
cp -f source dest           # NOT: cp source dest
mv -f source dest           # NOT: mv source dest
rm -f file                  # NOT: rm file

# For recursive operations
rm -rf directory            # NOT: rm -r directory
cp -rf source dest          # NOT: cp -r source dest
```

**Other commands that may prompt:**
- `scp` - use `-o BatchMode=yes` for non-interactive
- `ssh` - use `-o BatchMode=yes` to fail instead of prompting
- `apt-get` - use `-y` flag
- `brew` - use `HOMEBREW_NO_AUTO_UPDATE=1` env var

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:1105d646 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->
## Beads Issue Tracker

Use Beads (`bd`) for durable task tracking in repositories that include it. Use the `beads` skill at `.agents/skills/beads/SKILL.md` (project install) or `~/.agents/skills/beads/SKILL.md` (global install) for Beads workflow guidance, then use the `bd` CLI for issue operations.

### Quick Reference

```bash
bd ready                # Find available work
bd show <id>            # View issue details
bd update <id> --claim  # Claim work
bd close <id>           # Complete work
bd prime                # Refresh Beads context
```

### Rules

- Use `bd` for all task tracking; do not create markdown TODO lists.
- Run `bd prime` when Beads context is missing or stale. Codex 0.129.0+ can load Beads context automatically through native hooks; use `/hooks` to inspect or toggle them.
- Keep persistent project memory in Beads via `bd remember`; do not create ad hoc memory files.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.
<!-- END BEADS CODEX SETUP -->
