#!/usr/bin/env bash
# Build a Marp deck to HTML with the vendored rose-pine theme. Needs network access only
# the first time npx fetches the pinned marp-cli; the built deck is self-contained.
#
# Usage: build.sh [--pdf] [FILE.md] [-o OUT.html]
#   FILE.md  deck to build (default: agent-setup.md next to this script)
#   -o       output file (default: FILE.html next to the deck); --pdf also writes FILE.pdf
set -euo pipefail

usage() { echo "usage: $0 [--pdf] [FILE.md] [-o OUT.html]" >&2; exit 2; }

here="$(cd "$(dirname "$0")" && pwd)"
pdf=false
input=""
output=""
while (($#)); do
  case "$1" in
    --pdf) pdf=true ;;
    -o) [[ $# -ge 2 ]] || usage; output="$2"; shift ;;
    -h|--help) usage ;;
    -*) echo "unknown option: $1" >&2; usage ;;
    *) [[ -z "$input" ]] || usage; input="$1" ;;
  esac
  shift
done

input="${input:-$here/agent-setup.md}"
[[ -f "$input" ]] || { echo "no such file: $input" >&2; exit 1; }
[[ "$input" == *.md ]] || { echo "not a Markdown file: $input" >&2; exit 1; }
output="${output:-${input%.md}.html}"

# --html: the deck uses a few <div>s for columns and boxes; it is our own content.
MARP=(npx --yes @marp-team/marp-cli@4.3.1 --theme-set "$here/rose-pine.css" --html)

"${MARP[@]}" "$input" -o "$output"
if $pdf; then
  "${MARP[@]}" "$input" --pdf --allow-local-files -o "${output%.html}.pdf"
fi
