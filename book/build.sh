#!/usr/bin/env bash
# Build the website: the Marp deck becomes book/deck/agent-setup.html, then Jupyter Book
# builds the site into book/_build/html. Needs node (for npx) and uv.
#
# Usage: book/build.sh [jupyter-book build options]   e.g. book/build.sh --html
#   With no options it only builds the slides; then run `jupyter-book start` in book/
#   (see the README) for a local preview.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"

rm -rf deck
mkdir -p deck
../slides/build.sh ../slides/agent-setup.md -o deck/agent-setup.html

if [[ $# -gt 0 ]]; then
  uvx --from jupyter-book==2.1.7 jupyter-book build "$@"
fi
