---
title: Getting started checklist
---

## Start locally

- [ ] Follow the [clone and test instructions](index.md#run-the-examples-locally). Install dependencies once, then run `uv run pytest -q` from the clone.
- [ ] For the [direnv demo](chapters/01-direnv.md), enable the shell hook and follow `examples/direnv-demo/README.md`. The fixture uses fake keys.
- [ ] Try [Beads](chapters/04-beads.md) with `examples/beads-demo/` or run the [MLflow example](chapters/06-mlflow.md) against a local tracking server.
- [ ] Optional [Beads Viewer](chapters/04-beads.md#explore-issues-with-beads-viewer) demo. Run `brew install beads_viewer`, then `bv` in the demo repo. Press `g` to explore dependencies.

## Create a project

- [ ] Install Git, Python 3, uv, Beads and direnv. Set your Git name and email. Follow [chapter 8](chapters/08-template.md) to create a local project from the public v0.3.0 release. Keep the defaults to work without Azure.
- [ ] Run `uv sync --locked`, `uv run pytest -q` and `bd ready` in the new directory. Check the skills in `.agents/skills/`. The default project includes the [marimo skills](chapters/05-marimo.md).
- [ ] For clinical work, enable clinical guidance at creation time. Review `docs/readiness.md` with the owner. Keep development synthetic and confirm approved compute, agent scope, tracking and human review before handling records.

## Add services when you need them

- [ ] For Azure, follow [chapter 1](chapters/01-direnv.md) to set up your own key files and direnv helpers. The example key sets `IIL` and `AIDA` refer to local configurations.
- [ ] For [OpenCode](chapters/03-opencode.md), configure your provider. If using `examples/opencode.json`, replace the example URLs, file paths and deployment names. Review [agent permissions](chapters/07-verification.md) and check the generated roles with `opencode debug agents`.
- [ ] Choose one workspace. For [herdr](chapters/02-herdr.md), run `herdr integration install opencode`. For [Orca](chapters/02-orca.md), add the clone and compare two worktrees with `git worktree list`. Both demos work locally.
- [ ] Try one issue from `bd ready` through testing and review. Keep changes local unless you intend to publish. In this setup, invoking `land-the-plane` authorizes a commit, push and issue sync.
- [ ] To collaborate, sign in with GitHub CLI and follow [chapter 8](chapters/08-template.md#share-a-private-project) to publish the project privately and share its Beads history.
