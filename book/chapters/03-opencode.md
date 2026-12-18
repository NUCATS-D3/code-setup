---
title: '3. OpenCode'
---

**What it is.** A terminal coding agent that works with many model providers. I
use Claude and GPT models hosted on Azure AI Foundry. The examples use
`IIL` and `AIDA` as local key-set names. Configure a provider you can access
and check its pricing before running an agent.

## Files

```text
~/.config/opencode/
├── opencode.json        # providers, default model
├── AGENTS.md            # global instructions for every session
├── tui.jsonc            # TUI plugins
└── plugins/             # e.g. herdr-agent-state.js (installed by herdr)
~/.agents/skills/        # skills shared across agents (OpenCode, Claude Code, Codex, …)
<project>/AGENTS.md      # project instructions (CLAUDE.md can just contain "@AGENTS.md")
```

## Providers: keys from files, not the environment

OpenCode runs one **background service** per machine, and every `opencode`
you start in any project talks to it. The service keeps the environment it
started with and **ignores your terminal's environment**. I tested this: with a
fake key exported in the terminal, a call still succeeded using the service's
key. So a provider that reads its key from an environment variable (the `env`
field) gets whatever key the service happened to start with, not the project's,
and keeps a rotated key until the service restarts.

Instead, each provider reads its key file from [chapter 1](01-direnv.md) with `{file:...}`, and
each Azure resource is its own provider. See
[`examples/opencode.json`](https://github.com/NUCATS-D3/code-setup/blob/main/examples/opencode.json):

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
`use azure` line still sets the keys for its scripts and SDKs ([chapter 1](01-direnv.md)).

## Rotate an Azure key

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

## Instructions: AGENTS.md

- **Global** (`~/.config/opencode/AGENTS.md`): applies everywhere. Keep it short.
  Mine mostly tells the agent which tools to use, for example "use herdr-web-browser
  for previews".
- **Project** (`AGENTS.md` at the repo root): an operating manual for agents.
  Good ones say what the project is, how to run and test it, the rules that
  must not be broken (for example "never read PHI datasets"), and where things live.
  See `~/projects/feinberg/lapidary/AGENTS.md` for a full example.

## Skills

A skill is a folder with a `SKILL.md`. Its frontmatter `description` tells the agent when
to load it. The agent loads the full instructions only when they are relevant, so
having many skills costs little context. Mine are in `~/.agents/skills/`:

| Skill | Use |
|---|---|
| `beads` | How to use `bd` for task tracking ([chapter 4](04-beads.md)) |
| `land-the-plane` | Say "land the plane": finish, verify, commit, push, sync beads |
| `clean-code` | Find dead code and real defects without changing behavior |
| `marimo-notebook`, `marimo-pair`, `jupyter-to-marimo`, … | marimo work ([chapter 5](05-marimo.md)) |
| `omop-query` | SQL against OMOP CDM databases |
| `writing-for-humans` | Style guide for write-ups |
| `find-skills` | Find and install more skills |

The [project template](08-template.md) supplies the landing skill and offers
project-local evaluation and clinical guidance. Beads adds its integration
during initialization. Install marimo, OMOP and clean-code skills separately
when needed. Check which skills are already available before installing copies.

## Handy habits

- Use **subagents** for parallel or exploratory work, so the main session's context
  stays clean.
- Use **worktrees** when two agents need to edit the same repo at the same time.
- Use **project plugins** as guardrails. For example, lapidary's
  `.opencode/plugins/lapidary-guard.js` blocks reads of sensitive paths before any
  tool call runs.

**Demo:** `cd` into a project and run `opencode`; ask it to "explain this repo"; show
a skill being loaded; show `/models`. `/models` lists every model of every
provider you have configured, so a presenter's personal providers appear next to
the four in `examples/opencode.json`; type `azure` in its search box to narrow it.
