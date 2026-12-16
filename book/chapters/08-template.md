---
title: '8. Starting a project from the template'
---

Chapters 1 to 7 set up your **machine** once. Each new **project** needs its own
pieces too: an `.envrc` that names a key set, an OpenCode model, an `AGENTS.md`
with Verify commands and rules, tests, CI, Beads, and a guard against committing
patient data. The private repository
[NUCATS-D3/agent-project-template](https://github.com/NUCATS-D3/agent-project-template)
packages them as a [Copier](https://copier.readthedocs.io/) template, so a new
project starts with all of them in place.

## Create a project

You need the machine setup from chapters 1 to 7 (at least uv, Beads, direnv,
and the key files) and `gh auth login`, because the template is private.

```sh
cd ~/projects
uvx copier copy --trust gh:NUCATS-D3/agent-project-template cohort-notes
```

Copier asks a few questions. Press Enter to accept a default. Each default is
pre-filled as editable text, so to give your own answer clear it first with
**Ctrl-U**; otherwise what you type is appended to the default. The name and
email defaults are the template author's: type your own.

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

`bd init` prints about 50 lines of database setup and "No Dolt remote
configured"; both are expected. The remote is set when you publish the project.

## What you get

```text
cohort-notes/
├── .envrc / .envrc.example   use azure AIDA, use secrets tokens HF_TOKEN, MLflow settings; no keys
├── opencode.json             {"model": "azure-claude-aida/claude-opus-5-5"}
├── AGENTS.md, CLAUDE.md      Verify commands and rules for agents, plus two Beads sections
├── pyproject.toml, uv.lock   uv project; pytest skips tests marked llm unless you pass -m llm
├── src/cohort_notes/         your package
├── tests/                    a smoke test, and a pattern for a real-model quality gate
├── notebooks/explore.py      optional marimo starter
├── scripts/                  check_sensitive.py and install-hooks.sh (the PHI check)
├── .sensitive-allow          exceptions for the check, for synthetic data only
├── .agents/skills/           land-the-plane (also linked from .claude/skills) and beads
├── .claude/, .codex/, .cursor/  hooks that bd init adds for those agents
├── .beads/                   the issue tracker
└── .github/workflows/        the PHI check on every file, then the offline tests
```

## First steps

```sh
cd cohort-notes
uv run pytest -q                                # 1 passed, 1 deselected (the llm test)
bd create "Load the synthetic cohort" -t task   # the first issue
opencode                                        # uses the AIDA model from opencode.json
```

`AGENTS.md` is a starting point: add what the project is, its data rules, and
where things live, as [chapter 3](03-opencode.md) describes.

## Publish it

```sh
gh repo create NUCATS-D3/cohort-notes --private --source . --push
bd dolt push --yes   # first time only: publish the issue history (chapter 4)
git push             # pushes the sync.remote commit that bd just made
```

## Teammates joining

A clone has the code and the hook scripts, but not the local setup. Wait until
the owner has run `bd dolt push` (above): before that, `bd bootstrap` finds no
issues on GitHub and quietly creates an empty database, with the prefix
`cohort_notes` instead of `cohort-notes`. Then each teammate, after their own
machine setup:

```sh
gh repo clone NUCATS-D3/cohort-notes && cd cohort-notes
cp .envrc.example .envrc && direnv allow   # names the key set; no keys
sh scripts/install-hooks.sh                # Beads' hooks plus the PHI check
bd bootstrap                               # the issue database from GitHub
chmod 700 .beads                           # bd warns when others can read it
uv sync && uv run pytest -q
```

In a clone, `install-hooks.sh` installs Beads' hooks and the check into
`.git/hooks`; the order of the last three commands doesn't matter. Skipping
`install-hooks.sh` leaves the clone without the local check, and CI then catches
problems only after the push.

## When the PHI check blocks a commit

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
- **Synthetic test data:** keep it under `tests/fixtures/synthetic/` and add
  `path tests/fixtures/synthetic/*` to `.sensitive-allow`; the allow-list
  matches paths, so a synthetic file elsewhere is still blocked. For a single
  line, put `sensitive-scan: allow` anywhere on it (in a comment where the
  format has one).
- **Staff emails:** add `email-domain <domain>` to `.sensitive-allow`
  (`northwestern.edu` is there already).
- **Never** `git commit --no-verify` to get past it. CI runs the same check on
  every file anyway (`python3 scripts/check_sensitive.py --all`), and the
  project's `AGENTS.md` tells agents to stop and ask instead.

Patterns cannot recognise patient names or free-text clinical details, so the
check is a guardrail, not de-identification. Treat a clean result as "nothing
obvious", not "no PHI".

## Keep a project up to date

When the template improves (a new rule in the check, a better `AGENTS.md`):

```sh
git status                  # Copier needs a clean working tree
uvx copier update --trust --defaults   # merges the new version; --defaults reuses your answers
git diff                    # review, resolve any conflict markers, then commit
```

Where both you and the template changed the same lines, Copier leaves git
conflict markers. `bd init` appends to `.gitignore` and `AGENTS.md`, so those
two files are the usual places.

**Demo:** create a project with the AIDA key set, show the questions and the
setup steps, run `uv run pytest -q`, and open `opencode` to show the AIDA model.
Then stage a synthetic CSV and commit: the check blocks it without showing the
contents. Move it to `tests/fixtures/synthetic/`, add that path to
`.sensitive-allow`, and commit again to show the synthetic-data route. Finish with `bd create` for a first issue.
