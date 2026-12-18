---
title: '2. herdr: a terminal workspace for agents'
---

**What it does.** herdr is a persistent terminal multiplexer (similar to tmux)
built for running coding agents. It gives you workspaces, tabs, and panes, and its
sidebar shows each agent's state: working, waiting for you, or done.
Sessions keep running after you close the window, and you can reattach from
another machine.

## Basics

```sh
herdr                         # launch or attach to the default persistent session
herdr --session analysis      # a separate named session
herdr session attach analysis
herdr status                  # client/server status
herdr update                  # self-update
```

## Agent integration

herdr learns each agent's state from a small hook that you install once for each agent:

```sh
herdr integration status          # check which are installed or outdated
herdr integration install opencode
herdr integration install claude  # if you also use Claude Code
```

For OpenCode this writes `~/.config/opencode/plugins/herdr-agent-state.js`. Do
not edit it, because reinstalling overwrites it. Run `herdr integration status` after you
update herdr; the hooks fall out of date when herdr updates.

## Plugins I use

| Plugin | What it gives you |
|---|---|
| `herdr-web-browser` | A browser pane beside the agent. The agent can open, screenshot, and read console and network output for a local dev server. |
| `herdr-file-viewer` | A git-aware, read-only file viewer in a split pane |
| `vscode-herdr-cockpit` | Opens the current workspace in VS Code, Cursor, or Positron for reviewing diffs |
| `dbx` (my own) | Browse and query PostgreSQL, SQLite, and DuckDB from herdr |

Run plugin actions from the herdr command palette. For the browser, run
**"Browser: set up agents"** once so the agents know to use it.

## Remote access

The remote examples use `lab-server` as a sample SSH alias. Substitute your
own host, or stay in a local workspace if you have no server.

The setup I recommend for heavy jobs or data that must stay on a server: run herdr
**on the server**, and attach to it from your laptop over SSH. Agents keep running
when your laptop sleeps or the VPN drops.

```sh
# One-off attach (uses your ~/.ssh/config host aliases)
herdr --remote user@server
herdr --remote lab-server --session main

# Or save the machine so it appears in the sidebar
herdr machine add user@server --label lab-server
herdr machine list
herdr machine status          # check without prompting for auth
herdr machine reconnect lab-server
```

`herdr machine add` installs or prepares the herdr server on the remote host. If
`herdr machine status` reports that the remote Herdr server "is stopped or
incompatible", start it once with `herdr --remote lab-server --session default`.
Tips:

- Put the host in `~/.ssh/config` with `ControlMaster auto` / `ControlPersist 10m`
  so reconnecting is fast and you are not asked for MFA every time.
- direnv and `.envrc` files need to be set up on the server too, because agents
  there run in the server's shell.
- `--remote-keybindings local` (the default) keeps your laptop's keybindings.

## The desktop app

There is also a native Herdr app (`Herdr.app` on macOS). It runs on a separate
backend, **herdr-core**, which has its own command, `hc`, instead of the
terminal `herdr` server.

```sh
curl -fsSL https://releases.herdr.dev/app/install.sh | sh   # installs the app and herdr-core
```

Like the other install scripts, this one runs with your account's rights; read
it before you run it the first time.

To add a remote machine in the app:

1. Open the machine menu at the bottom of the sidebar (or **Settings**) and
   choose **Add machine**.
2. Pick a host from your `~/.ssh/config`, or type a target such as
   `user@server` or `user@server:2222`.
3. The machine and its workspaces appear in the sidebar. Click one to switch to it.

If the machine needs a password or MFA code, a new host key, or herdr-core
installed, the app shows a command to run in a terminal instead:

```sh
hc machine add lab-server            # or user@server; --name sets the sidebar label
hc machine ls                         # should show "connected"
hc machine login lab-server          # when it asks you to log in again
```

Things to know:

- **The app and terminal `herdr` keep separate machine lists.** A machine added with
  `herdr machine add` doesn't appear in the app, and vice versa.
- **Their sessions are probably separate too.** Each appears to run its own
  server, so agents started from terminal `herdr` on a server are unlikely to show
  up in the app. Pick one for each server.
- On a Linux server, agents may stop when you log out. If so, Add machine and
  **Settings → Machines** warn you and show the command that fixes it.

## Preparing a server for agents

The server needs its own copy of the tools, config, and keys, because agents there
run in the server's shell. Without sudo, everything can go in your home directory
(this assumes `~/.local/bin` is on the server's `PATH`). As on the laptop, read
each install script before piping it to a shell:

```sh
# OpenCode 2, without editing shell files; then put it on PATH
curl -fsSL https://opencode.ai/v2/install | bash -s -- --no-modify-path
ln -sf ~/.opencode/bin/opencode ~/.local/bin/opencode

# direnv as a static binary (x86_64 or ARM), plus the hook for bash.
# direnv publishes no checksums; the download comes straight from its GitHub releases.
case $(uname -m) in aarch64 | arm64) arch=arm64 ;; *) arch=amd64 ;; esac
curl -fsSL -o ~/.local/bin/direnv \
  "https://github.com/direnv/direnv/releases/latest/download/direnv.linux-$arch"
chmod +x ~/.local/bin/direnv
echo 'eval "$(direnv hook bash)"' >> ~/.bashrc
```

Then, from your laptop, give the server the keys the same way as your laptop
(chapters [1](01-direnv.md) and [3](03-opencode.md)): the key-set folder,
owner-only, the helpers, and the OpenCode config, which points to the key files
but holds no keys. Each project's `.envrc` there then only names a set
(`use azure IIL`), followed by `direnv allow`.

```sh
ssh <server> 'mkdir -p ~/.config/direnv/lib ~/.config/opencode && mkdir -m 700 -p ~/.config/secrets/azure'
scp -rp ~/.config/secrets/azure/IIL <server>:.config/secrets/azure/   # keeps modes 700/600
scp ~/.config/direnv/lib/{azure,secrets}.sh <server>:.config/direnv/lib/
scp ~/.config/opencode/opencode.json <server>:.config/opencode/
```

Copy only the key sets that the server's projects need. A shared server's admins
can read your files, so prefer separate, low-permission keys there. Check the
setup from your laptop through the app's connection:

```sh
hc exec --on <machine> 'bash -lc "opencode --version; direnv version"'
hc exec --on <machine> 'bash -lc "touch ~/.config/opencode/opencode.json; opencode run \"Reply with exactly: OK\""'
```

If OpenCode's providers read keys from the environment instead (an `env`
field), the server's background service keeps the keys it started with: after
installing or rotating keys, run `opencode service restart`, or Azure answers
"Access denied due to invalid subscription key".

**Demo:** in the Herdr app, open a workspace on the server machine, start
`opencode` in a project there, and show its status in the sidebar next to your
local agents. Close the app and reopen it: the remote agent is still running.

Before presenting, connect to a VPN if your server requires it. Run
`hc machine ls` and check that each server shows "connected". If a server is
unreachable, show the same steps in a local workspace.
