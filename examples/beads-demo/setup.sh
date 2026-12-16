#!/bin/sh
# Build a throwaway git repo with a small Beads dependency chain for the demo.
# Usage: ./setup.sh [dir]   (default: ${TMPDIR:-/tmp}/beads-demo). Rerun to reset.
set -eu

tmp=${TMPDIR:-/tmp}
dir=${1:-${tmp%/}/beads-demo}
marker=.beads-demo-scratch

if [ -e "$dir" ]; then
  if [ -f "$dir/$marker" ]; then
    rm -rf "$dir"
  else
    echo "$dir exists and was not made by this script; pick another dir." >&2
    exit 1
  fi
fi

mkdir -p "$dir"
cd "$dir"
touch "$marker"
git init -q
echo "$marker" >> .git/info/exclude # keep it out of git status and commits
bd init --prefix demo --skip-agents --skip-hooks --non-interactive --quiet

bd create "Clinic visits dashboard" -t epic -p 1 --id demo-1 --silent \
  -d "Monthly visits per clinic for clinic leads." >/dev/null
bd create "Load clinic visits data" -t task -p 1 --parent demo-1 --silent \
  --acceptance "DataFrame with clinic, month, visits; 48 rows." >/dev/null
bd create "Add monthly visits chart" -t task -p 2 --parent demo-1 --silent \
  --deps blocked-by:demo-1.1 --acceptance "Line chart, one line per clinic." >/dev/null
bd create "Write summary for clinic leads" -t task -p 2 --parent demo-1 --silent \
  --deps blocked-by:demo-1.2 >/dev/null
bd create "Decide no-show threshold for flagging clinics" -t decision -p 1 --parent demo-1 --silent \
  -d "Human decision: agents must not resolve this." >/dev/null

echo "Demo repo ready: $dir"
bd ready
