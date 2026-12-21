# My agent coding setup

A walkthrough of the tools I use to work with coding agents: direnv,
[herdr](book/chapters/02-herdr.md) or [Orca](book/chapters/02-orca.md), OpenCode, Beads, marimo, MLflow, verification, and a project template. It is
published as a [Jupyter Book](https://jupyterbook.org/) with the team tutorial's
slides embedded:

[Read the tutorial](https://nucats-d3.github.io/code-setup/) · [Getting started](https://nucats-d3.github.io/code-setup/getting-started/) · [Slides](https://nucats-d3.github.io/code-setup/slides/)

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

## Try the examples

Install Git and [uv](https://docs.astral.sh/uv/). The first sync downloads
dependencies. The offline tests use synthetic data and need no GitHub login,
Azure keys or running MLflow server.

```sh
git clone https://github.com/NUCATS-D3/code-setup.git
cd code-setup
uv sync --locked
uv run pytest -q
```

To start a separate project, follow [chapter 8](book/chapters/08-template.md)
using the [public Copier template](https://github.com/NUCATS-D3/agent-project-template/releases/tag/v0.3.0).

## Working on this repo

```sh
# Optional contributor setup from inside the clone, with Beads installed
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
from a subpath. Run `BASE_URL=/code-setup book/build.sh --html` to reproduce
the Pages build. Leave `BASE_URL` unset for local previews at the domain root.

## Reuse and credits

The [MIT license](LICENSE) covers original code, configuration, agent
instructions, skills, synthetic fixtures and code examples, including those
in the book and slides. The original teaching text, figures and speaker notes
in `book/` and `slides/` use [CC BY 4.0](LICENSES/CC-BY-4.0.txt).

When adapting the teaching materials, credit Will Thompson and NUCATS D3,
link to [My agent coding setup](https://github.com/NUCATS-D3/code-setup)
and [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and describe
your changes. Keep existing credits and license notices with redistributed material.

Third-party files retain their own terms.

- [Beads](https://github.com/gastownhall/beads/tree/v1.3.4) supplied the
  Beads skill, managed hooks, setup instructions and editor integrations.
  Keep the [Beads MIT notice](LICENSES/Beads.txt) with those copies.
- [Rosé Pine for Marp](https://github.com/rainbowflesh/Rose-Pine-For-Marp)
  came via [marp-community-themes](https://github.com/rnd195/marp-community-themes/blob/fbaf155/themes/rose-pine.css).
  The CSS header describes local edits. The [theme notice](LICENSES/Marp-theme.txt)
  covers both sources and appears on the final slide.
