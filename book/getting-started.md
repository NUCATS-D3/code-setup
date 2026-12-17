---
title: Getting started checklist
---

- [ ] Install the prerequisites (on the [home page](index.md)), get access to the repo, `gh auth login`, and clone it; add the direnv hook to `~/.zshrc`
- [ ] Put your Azure keys in `~/.config/secrets/azure/<SET>/` (one file per value) and other tokens in `~/.config/secrets/tokens.env` (all mode 600), install `examples/direnv-lib/*.sh` in `~/.config/direnv/lib/`, and add `use azure <SET>` and `use secrets tokens ...` to `~/projects/.envrc`; run `direnv allow`
- [ ] Install opencode (prerequisites); copy [`examples/opencode.json`](https://github.com/NUCATS-D3/code-setup/blob/main/examples/opencode.json) to `~/.config/opencode/`, change the resource URLs and model names to your deployments, and add the secrets deny rules ([chapter 7](chapters/07-verification.md)). Its providers already read the key files with `{file:...}` ([chapter 3](chapters/03-opencode.md))
- [ ] Install herdr (prerequisites); run `herdr integration install opencode`
- [ ] Install skills into `~/.agents/skills/`: for projects without local skills, copy this repo's `.agents/skills/beads` and `.agents/skills/land-the-plane`. For notebooks run `npx skills add marimo-team/skills --skill marimo-notebook -g` and `npx skills add marimo-team/marimo-pair --skill marimo-pair -g` ([chapter 5](chapters/05-marimo.md)'s demo needs `marimo-pair`)
- [ ] Create a project from the template ([chapter 8](chapters/08-template.md)): `uvx copier copy --trust --vcs-ref e0a978e5cb88 gh:NUCATS-D3/agent-project-template <name>`, then publish it with `gh repo create`, `bd dolt push --yes`, and `git push`. For an existing project, run `bd init` and add a **Verify** section to its `AGENTS.md` instead
- [ ] For a clinical project select clinical guidance, open `docs/readiness.md` and identify the human owner. Use synthetic inputs during setup. Confirm approved compute, agent scope, tracking and human review before clinical work.
- [ ] Verify the generated OpenCode roles with `opencode debug agents` and run `uv sync --locked && uv run pytest -q`.
- [ ] Start the local MLflow server ([chapter 6](chapters/06-mlflow.md)), set the tracking URI, and run `examples/mlflow_tracking.py`
- [ ] Try one issue from start to finish: `bd ready`, agent implements, show the test output, "land the plane"
