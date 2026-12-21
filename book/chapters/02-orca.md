---
title: '2B. Orca and Git worktrees'
---

Choose this track to give two tasks separate copies of a project. Choose
[herdr](02-herdr.md) if you want to show how to reconnect to a running
terminal session. Both tracks take about ten minutes and lead to
[OpenCode](03-opencode.md).

## What a worktree gives you

Imagine an agent is editing the notebook while you review the last committed
version. In two terminals in the same checkout, you both see every saved
edit. A Git worktree gives the agent another directory and branch. You share
the repository's commit history, and each checkout has its own files and
staging area. Orca groups terminals, agents and browser tabs by workspace.

## Open the project

Install [Orca](https://github.com/stablyai/orca) and start the desktop app.
Use a terminal in Orca for these commands. On Linux outside the app, use
`orca-ide` because `orca` can launch the GNOME screen reader.

Start at the root of the [tutorial clone](../index.md#run-the-examples-locally).
Check the CLI and add the repository once. Skip the last command if the
project is already in Orca.

```sh
orca --version
git status -sb
orca repo add --path "$PWD"
```

## Demo: compare two checkouts

**1. Keep the original terminal open.** From the clone, create a separate
worktree for the notebook task. The command opens it in Orca. Pick a fresh
name if you have already run this demo.

```sh
orca worktree create --repo "path:$PWD" --name notebook-demo --no-parent --activate
```

**2. Check where the next command will run.** Open a terminal in the new
workspace and run these commands there.

```sh
orca worktree current
git worktree list
git status -sb
```

Point out the two paths and branch names. The new checkout starts from a
commit. Uncommitted edits in the original directory stay there. Check the
project's setup instructions before running an agent. Ignored files such
as `.envrc` and `.venv` may be absent. For this offline demo, use
`uv sync --locked` if you need the dependencies.

**3. Show the difference.** In the new workspace, add a short sentence to
`README.md` in the editor and save. Run the following command in both
terminals. Only the new checkout should show your sentence.

```sh
git diff -- README.md
```

Undo your sentence in the editor, save, and check the diff again. If OpenCode
is configured, start `opencode` in the new workspace and ask it to identify
the current branch and explain the notebook's clinic picker without editing
files. Otherwise continue to [chapter 3](03-opencode.md) for setup.

The worktree remains available for later exercises. Before removing it in
Orca, check `git status -sb` there and keep any work you need. Two local
worktrees still share system resources. For example, use separate ports if
you start two MLflow servers.

## Optional marimo plugin

The [marimo plugin](https://github.com/NUCATS-D3/marimo-plugin) is private
to NUCATS-D3. You can also use [plain marimo](05-marimo.md) without it.

From a directory where you keep projects, clone the plugin once. If you
already set it up for herdr, reuse that checkout and run just the last
command from its root.

```sh
git clone https://github.com/NUCATS-D3/marimo-plugin.git
cd marimo-plugin
uv tool install --editable .
orca plugin install ./orca-plugin
```

Review the permissions shown with `approval_required`. If you accept them,
run the command Orca prints with `--approve` and its fingerprint. Keep the
clone in place for the editable install.

Back in the tutorial workspace, choose **marimo: Open notebook** from the
command palette (**Cmd+Option+M** on macOS or **Ctrl+Alt+M** on Linux and
Windows). The editor opens beside your pane. If the folder browser appears,
choose `examples/demo_notebook.py`. Run the cells, then use a terminal in
that same worktree to check which notebook the agent sees.

```sh
marimo-plugin --pair
marimo-plugin --pair -c 'print(selected.height)'
```

Save before closing the browser tab. Closing it stops the managed editor.
