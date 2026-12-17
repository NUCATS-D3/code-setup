# My agent coding setup

A walkthrough of the tools I use to work with coding agents: direnv, herdr,
OpenCode, Beads, marimo, MLflow, verification, and a project template. It is
published as a [Jupyter Book](https://jupyterbook.org/) with the team tutorial's
slides embedded:

**https://reimagined-adventure-9e6qq5p.pages.github.io/** (NUCATS-D3 members only)

Pushing changes to `book/` or `slides/` rebuilds and redeploys the site.

## Teaching the clinical workflow

Use synthetic inputs throughout the demos. [Chapter 8](book/chapters/08-template.md)
covers the optional clinical project setup and human review. The medication
demo saves raw synthetic notes and model replies to MLflow. Show the existing
final run from [chapter 7](book/chapters/07-verification.md) and keep live
evaluations on dev. Allow 85 minutes including questions and transitions.

## What is in this repo

| Path | What it holds |
|---|---|
| `book/` | The book: `myst.yml` (configuration and table of contents), `index.md`, one page per chapter in `chapters/`, `getting-started.md`, and `slides.md`, which embeds the deck |
| `slides/agent-setup.md` | The slides, in [Marp](https://marp.app/) markdown. Speaker notes and demo cues are HTML comments; press `p` in the deck for presenter view |
| `slides/rose-pine.css` | The [Rosé Pine](https://github.com/rainbowflesh/Rose-Pine-For-Marp) Marp theme by rainbowflesh (MIT), vendored from [marp-community-themes](https://rnd195.github.io/marp-community-themes/theme/rose-pine.html) |
| `examples/` | Files the chapters refer to: direnv helpers and demos, the OpenCode config, the Beads demo, the MLflow example, the marimo notebook |
| `src/code_setup/medeval/`, `tests/` | The eval demo from the Verification chapter (`uv run pytest -q`) |
| `AGENTS.md` | Instructions for coding agents working in this repo |

## Working on this repo

```sh
gh repo clone NUCATS-D3/code-setup && cd code-setup
bd bootstrap                              # the issue database
git config core.hooksPath .beads/hooks    # pre-push runs the offline tests
uv sync --locked && uv run pytest -q
```

The pre-push hook tests your working tree, not exactly the commits being
pushed; CI (`.github/workflows/tests.yml`) tests the pushed commit.

## Build and preview

You need `uv` and `node` (for `npx`).

```sh
slides/build.sh                 # slides/agent-setup.html; add --pdf for a PDF too
book/build.sh                   # the deck into book/deck/, which the book serves
cd book && uvx --from jupyter-book==2.1.7 jupyter-book start   # http://localhost:3000
```

Book pages reload as you save. After editing the deck, run `book/build.sh`
again (the server can keep running) and reload the page. `book/build.sh --html`
builds the whole site into `book/_build/html`, as the deploy workflow
(`.github/workflows/pages.yml`) does.

The slides page embeds the deck with a site-root path (`/deck/agent-setup.html`).
`book/plugins/base-url.mjs` prefixes `BASE_URL` to it when the site is served
from a subpath; the private Pages site is served from its domain root, so the
workflow leaves `BASE_URL` unset.
