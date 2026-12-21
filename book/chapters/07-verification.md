---
title: '7. Verification testing for agent coding'
---

The main rule: **an agent saying "done" proves nothing.** Agents are fluent and
confident, and they sometimes report tests they never ran, or tests that cannot
fail. My setup is built so that I check evidence, not claims.

## 1. Define "correct" before the code exists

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

## 2. Make the checks one command, and put it in AGENTS.md

The agent should never have to guess how to test. In the project AGENTS.md:

```md
## Verify
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run --no-sync python tools/acceptance.py --require-all
```

## 3. Ask for evidence, not summaries

- "Run the tests and show me the output", not "did the tests pass?".
- For a bug fix: **write a failing test first**, show that it fails, then fix the bug
  and show that it passes. A test that never failed may not test anything.
- For UI work: use `herdr-web-browser` or the Orca workspace browser. Take a
  screenshot and check the console and network for errors.
- For data or ML work: every reported metric must cite an MLflow run ID
  ([chapter 6](06-mlflow.md)), and the test split is used once.

## Worked example: let an eval set guide LLM coding

This repo includes a small demo in
[`src/code_setup/medeval`](https://github.com/NUCATS-D3/code-setup/tree/main/src/code_setup/medeval). An LLM extracts each
medication's name, dose, and frequency from short clinical notes. The 24 notes
in `data/medications_v1.jsonl` are **synthetic**, and each one has a gold label:
16 are in the dev split and 8 in the test split.

**Keep this demo synthetic.** The extractor sends each note to the configured
model when using the LLM. The evaluation saves note text, labels, predictions
and raw replies in MLflow, including partial results on failure. Never substitute
patient records. See [tracking guidance](06-mlflow.md).

| Piece | What it does |
|---|---|
| `normalize.py` | Canonical forms, so `500mg twice a day` equals `500 mg BID` |
| `scoring.py` | Matches medications by name; reports name and strict (name + dose + frequency) precision, recall, and F1, plus a typed error list |
| `extractors.py` | An offline rule-based baseline and an LLM extractor with versioned prompts (`v1`, `v2`) |
| `run.py` | Runs an extractor and logs one MLflow run: parameters, metrics, git commit, Beads issue, prompt, every prediction, and every error |
| `cli.py` | `code-setup eval` and `code-setup compare` |

The tests are in two groups:

```sh
uv run pytest -q          # offline: normalizer, scorer, parser, MLflow logging, CLI
MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q   # real model: known hard cases and a dev quality gate (strict F1 ≥ 0.9)
MEDEVAL_PROMPT=v1 MEDEVAL_RUN_PAID=1 uv run pytest -m llm -q   # the same against prompt v1, which fails
```

With the MLflow server from [chapter 6](06-mlflow.md) running and `.envrc` loaded:

```sh
export BEADS_ISSUE_ID="<issue-id>"       # tags each run with the task
uv run code-setup eval --extractor baseline
uv run code-setup eval --prompt v1       # the LLM, first prompt
uv run code-setup compare <run-a> <run-b>
```

`eval` prints the run ID, the headline metrics, and the examples that were not
exactly right. Use dev for every live demo. The held-out evaluation below already
ran once. Show its recorded run in MLflow. The `--final` flag confirms intent
but does not prevent a repeat. `code-setup eval` logs to its own experiment, `med-extraction-eval`
(change it with `--experiment`), not to `MLFLOW_EXPERIMENT_NAME`, so open that
experiment in the MLflow UI.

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
IDs in the issue." The project's [`AGENTS.md`](https://github.com/NUCATS-D3/code-setup/blob/main/AGENTS.md) holds the rules that
keep this honest: dev split only, no loosening the scorer, and never lower the gate.

## 4. Guardrails that do not depend on the agent following rules

- **Project plugins or hooks** that block dangerous tool calls (lapidary's path guard).
- **A pre-commit check for PHI and secrets.** Projects created from the template
  ([chapter 8](08-template.md)) block commits with likely SSNs, MRNs, dates of birth, phone numbers,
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
    { "action": "read",  "resource": "*.envrc.*",      "effect": "deny" },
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

  The read rules stop the read tool; I checked that the agent can no longer read
  even a non-secret endpoint file under `~/.config/secrets/`. OpenCode's default
  rule only covers `*.env` names, and the key files have no extension, so the
  explicit rules matter. They do **not** stop the grep tool: OpenCode checks a
  grep against its search pattern, not the files it opens, so a grep pointed at
  a key file or `.envrc` prints the matching lines. I checked this with a dummy
  file whose read was denied. A grep across the whole repository skips
  git-ignored files such as `.envrc`, so the leak needs an explicit path. For
  agents that must never see keys, also deny
  `{ "action": "grep", "resource": "*", "effect": "deny" }`, as this
  repository's `tester` and `reviewer` agents do. The shell rule blocks any command that names the
  secrets folder, including your own setup commands run through the agent, so
  run those in your terminal. Shell rules only catch the commands they
  name, so also keep keys in the secrets folder ([chapter 1](01-direnv.md)), not in `.envrc` itself, and tell
  agents in `AGENTS.md` to check secrets by name only. The agent's shell still
  inherits your environment, so for real isolation give agents a separate,
  low-permission key.
- **Locked dependencies** (`uv sync --locked`) so "works on my machine" also means
  it works in CI.
- **CI** runs the offline suite on pull requests and pushes to main.

## 5. Independent review

- Start a **fresh subagent** (or a different model) to review the diff against
  the acceptance criteria. It has none of the original agent's assumptions.
- The `clean-code` skill does a review of the whole codebase and files its findings as Beads issues.
- Read the diff yourself before merging, especially the tests: check what they
  assert, not only that they pass.

## 6. Close the loop

"Land the plane" re-runs the checks and closes issues only with evidence. It
files follow-up work and leaves a handoff that the next session can start from with
`bd ready`.
