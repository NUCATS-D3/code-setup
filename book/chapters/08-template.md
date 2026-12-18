---
title: '8. Starting a project from the template'
---

Use the [public v0.3.0 release](https://github.com/NUCATS-D3/agent-project-template/releases/tag/v0.3.0)
to start a local Python project with tests, Beads and agent skills.
You can start here without completing the earlier chapters.

## Create a project

Install Git, Python 3, [uv](https://docs.astral.sh/uv/),
[Beads](https://github.com/gastownhall/beads) and [direnv](https://direnv.net/).
Set your Git commit name and email, then [enable the direnv hook](01-direnv.md).
On macOS, Homebrew users can install the tools with
`brew install git python uv beads direnv`.

Review the [setup tasks](https://github.com/NUCATS-D3/agent-project-template/blob/v0.3.0/copier.yml)
before running [Copier](https://copier.readthedocs.io/) with `--trust`.
It makes local commits and runs `direnv allow`. From a directory where
`cohort-notes` does not yet exist, run the following command.

```sh
uvx copier copy --trust --defaults --vcs-ref v0.3.0 https://github.com/NUCATS-D3/agent-project-template.git cohort-notes
```

The first run downloads dependencies. The defaults need no GitHub sign-in,
Azure account or model credentials. The project stays on your machine.

For the **clinical walkthrough**, add `-d clinical_project=true` before the
HTTPS URL when creating the project. To choose settings interactively, omit
`--defaults`. Keep Azure at `none` and other tokens blank unless you have
configured the [direnv helpers](01-direnv.md) and matching key files.

| Question | What it controls | Example |
|---|---|---|
| Project name | Folder, package (`cohort_notes`), and Beads issue prefix; lowercase and hyphens | `cohort-notes` |
| Description | First line of the README and `AGENTS.md` | `Cohort selection from clinical notes` |
| Name and email | Optional package author details saved in Git | blank |
| Python version | `requires-python` and `.python-version` | `3.12` |
| Azure key set | `use azure <SET>` in `.envrc`, and the model in `opencode.json` | `none` by default |
| Other tokens | `use secrets tokens ...` in `.envrc`; list only what the project needs | `HF_TOKEN` |
| MLflow experiment | `MLFLOW_EXPERIMENT_NAME` in `.envrc` | `cohort-notes` |
| Clinical project | Adds clinical and OMOP skills, guidance and an owner checklist | off by default |
| Evaluation skills | Adds local agent-evaluation and mlflow-tracking skills | yes |
| marimo notebook | Adds notebook skills and `notebooks/explore.py` | yes |

Copier initializes Git, locks dependencies and installs the pre-commit check
before the first commit. It runs `bd init`, installs the check alongside
the Beads hooks and allows direnv. The project has no Git remote yet.

## What you get

```text
cohort-notes/
├── .envrc / .envrc.example   local MLflow settings and optional key-set names
├── opencode.json             only when you select an Azure key set
├── AGENTS.md, CLAUDE.md      agent instructions and Beads integration
├── pyproject.toml, uv.lock   uv project; pytest skips tests marked llm unless you pass -m llm
├── src/cohort_notes/         your package
├── tests/                    smoke test, offline scoring test and opt-in synthetic model check
├── CONTRIBUTING.md           issue, independent tests, review and handoff
├── .opencode/agents/         tester and reviewer
├── docs/                     optional clinical guidance and readiness.md
├── notebooks/explore.py      optional marimo starter
├── scripts/                  check_sensitive.py and install-hooks.sh (the PHI check)
├── .sensitive-allow          exceptions for the check, for synthetic data only
├── .agents/skills/           role guides, Beads, landing and selected skills
├── LICENSES/                 reuse notices for the scaffold and bundled skills
├── .claude/, .codex/, .cursor/  hooks that bd init adds for those agents
├── .beads/                   the issue tracker
└── .github/workflows/        the PHI check on every file, then the offline tests
```

## First steps

```sh
cd cohort-notes
uv sync --locked
uv run pytest -q                                # 2 passed, 1 deselected
bd ready
bd create "Load the synthetic cohort" -t task --description="Read invented examples and verify their count."
```

If you use OpenCode, configure a provider and run `opencode debug agents`
to check the tester and reviewer. The default project leaves model selection
to your own configuration. Add project goals, data rules and file locations
to `AGENTS.md`, as [chapter 3](03-opencode.md) describes.

## Decide how the project may handle data

Select the clinical option when the project will eventually process records.
It starts with synthetic development. Open `docs/readiness.md` with the project
owner and assign the decisions below. Keep approvals in the designated
institutional system and record only shareable references in the project.

| Document | Decision |
|---|---|
| `data-handling.md` | Purpose, access, compute, retention and incident reporting |
| `agent-policy.md` | Approved tools and inputs, provider terms and human responsibilities |
| `experiment-tracking.md` | Destinations, aggregate metrics, suppression rules and output review |
| `clinical-validation.md` | Reference standard, validation plan, limitations and clinical sign-off |

Keep real records outside the coding workspace. An authorized operator runs
reviewed code in approved compute. A qualified human reviews results before
release. A passing test or completed checklist cannot grant permission.

## Try the workflow

Ask the tester to write an offline regression test from a Beads issue.
The developer implements the change and the reviewer checks the diff.
The generated `CONTRIBUTING.md` describes the paid synthetic box-color demo.
It requires explicit approval, an Azure OpenAI deployment, MLflow and a
command-scoped `PROJECT_RUN_PAID=1`. Running `-m llm` alone skips it.
This is a different project from the medication demo in chapter 7.

## Share a private project

Skip this step for local work. When you have permission to share the code
and issue history, install [GitHub CLI](https://cli.github.com/). These
commands create a private repository under your account. For an organization,
replace `cohort-notes` in the creation command with `OWNER/cohort-notes`.

```sh
gh auth login
gh repo create cohort-notes --private --source . --push
bd dolt push --yes   # first time only: publish the issue history (chapter 4)
git push             # pushes the sync.remote commit that bd just made
```

## Teammates joining

Wait for the owner to grant access and finish the first `bd dolt push`.
Install the same tools, sign in to GitHub and replace `OWNER` with the
account or organization that owns the private project.

```sh
gh auth login
gh repo clone OWNER/cohort-notes && cd cohort-notes
cp .envrc.example .envrc                  # review the file first
direnv allow
sh scripts/install-hooks.sh                # Beads' hooks plus the PHI check
bd bootstrap                               # the issue database from GitHub
chmod 700 .beads                           # bd warns when others can read it
uv sync --locked && uv run pytest -q
```

In a clone, `install-hooks.sh` installs the Beads hooks and the check in
`.git/hooks`. Skipping
`install-hooks.sh` leaves the clone without the local check, and CI then catches
problems only after the push.

## When the PHI check blocks a commit

After installation, a normal commit runs `scripts/check_sensitive.py` on the staged files. This is what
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
copy PHI into your terminal history or an agent's log from the matched text. Keep identifiers out of paths too. It looks for SSNs,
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
- **Staff emails** are checked by default. The `northwestern.edu` example
  in `.sensitive-allow` is commented out in v0.3.0. A domain exception covers
  all addresses and subdomains. Review that scope before enabling one.
- **Never** `git commit --no-verify` to get past it. CI scans tracked files on
  pull requests and pushes to main (`python3 scripts/check_sensitive.py --all`), and the
  project's `AGENTS.md` tells agents to stop and ask instead.

The hook covers staged files. Review model requests, notebook outputs and
experiment artifacts separately. Patterns cannot recognise patient names or free-text clinical details, so the
check is a guardrail, not de-identification. Treat a clean result as "nothing
obvious", not "no PHI".

## Keep a project up to date

For a project created from an older tag, run
`uvx copier update --trust --vcs-ref v0.3.0`
interactively. Check saved author details, Azure settings and domain exceptions.
Copier reuses previous answers. For routine updates, wait until a newer tag includes
the features you use. To accept defaults for new questions at that point:

```sh
git status                  # Copier needs a clean working tree
uvx copier update --trust --defaults   # merges the new version; --defaults reuses your answers
git diff                    # review and resolve any conflict markers
uv lock                     # refresh when dependency groups changed
uv sync --locked && uv run pytest -q
```

Where both you and the template changed the same lines, Copier leaves git
conflict markers. `bd init` appends to `.gitignore` and `AGENTS.md`, so those
two files are the usual places.

**Demo:** enable clinical guidance, leave Azure at `none`, show the clinical
checklist and run `uv run pytest -q`.
Then stage a synthetic CSV and commit: the check blocks it without showing the
contents. If you also staged a synthetic DOB note, run
`git restore --staged notes.md` first. Create `tests/fixtures/synthetic/` and
use `git mv` to move the staged CSV there. As the human presenter, add only
the exact synthetic file path to
`.sensitive-allow`, stage that change, and commit again to show the synthetic-data route. Finish with `bd create` for a first issue.
