# Beads demo (throwaway repo)

Show the core Beads loop on a small dependency chain without touching a real
project's issues. `setup.sh` builds a scratch git repo with its own issue
database (prefix `demo`), so every ID below is fixed.

```text
demo-1    [epic] Clinic visits dashboard
├── demo-1.1  Load clinic visits data            (ready)
├── demo-1.2  Add monthly visits chart           blocked by demo-1.1
├── demo-1.3  Write summary for clinic leads     blocked by demo-1.2
└── demo-1.4  Decide no-show threshold [decision] (ready; for a human)
```

## Setup (about 10 seconds)

```sh
examples/beads-demo/setup.sh          # creates ${TMPDIR:-/tmp}/beads-demo; rerun to reset
cd "${TMPDIR:-/tmp}/beads-demo"
```

The script only deletes a folder it created itself (it leaves a marker file).
Pass a different folder as the first argument if you like.

## Optional Beads Viewer walkthrough

Install [Beads Viewer](https://github.com/Dicklesworthstone/beads_viewer)
with `brew install beads_viewer`. From the scratch repo, run `bv`.

1. Press `g` to trace the chain from loading visits to charting them and writing the summary.
2. Press `Esc`, then `r`. The loader is ready. The chart is waiting.
3. Press `Esc` to clear the filter, then `q` to quit. Run the script below through the `bd close` step.
4. Reopen `bv` and press `r`. Find the newly ready chart, `demo-1.2`. Press `Esc`, then `b` to see the closed loader on the board.

For a quick comparison, run `bv --robot-next` before and after closing the
loader. With `bv` 0.30.0 the suggestion changes from `demo-1.1` to `demo-1.2`.
Keep the viewer's `.beads/issues.jsonl` snapshot in the scratch repo.

## Script

```sh
bd ready                              # epic demo-1, 1.1 and 1.4 are ready; 1.2 and 1.3 are not
bd show demo-1.2                      # acceptance criteria; DEPENDS ON 1.1, BLOCKS 1.3
bd show demo-1.4                      # "Type: decision": bd ready doesn't mark it
bd graph demo-1                       # layers: what can run now, what waits

bd update demo-1.1 --claim            # assign to me + in_progress, atomically
bd create "Share dashboard with clinic leads" -t task -p 2 --parent demo-1
bd dep add demo-1.5 --blocked-by demo-1.3

bd close demo-1.1 --reason "Loaded 48 rows; see examples/demo_notebook.py"
bd ready                              # demo-1.2 is now ready
bd graph demo-1                       # demo-1.5 sits at the end of the chain
```

Point out:

- `bd ready` is the agent's to-do list: open work with no open blockers. Closing
  `demo-1.1` is what makes `demo-1.2` appear.
- `--claim` is atomic, so two agents can't take the same issue.
- `--reason` should point to evidence (a test, file, or commit), so the next
  session can check the work without rereading the chat.
- `demo-1.4` is a `decision`. It shows up in `bd ready` like any other issue
  (only `bd show` says "Type: decision"), but it is for a person: agents must not
  close it.
- Child IDs (`demo-1.5`) come from the parent, so new work stays under its epic.

Nothing here touches git remotes; the demo database is local only.
