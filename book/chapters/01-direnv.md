---
title: '1. direnv: per-project environment variables'
---

**What it does.** When you `cd` into a directory that has a `.envrc` file, direnv
exports the variables in it. When you leave the directory it removes them. You
do not have to run `source` by hand, and keys are not left in your global shell.

**Why it matters for agents.** The agent starts in your shell, so it uses
whichever key and endpoint the directory loads. Different projects can use
different Azure resources, quotas, or billing accounts without any changes to
the agent's configuration.

To try direnv without an Azure account, enable the hook in step 1 and follow
the fake-key demo at the end of the chapter. `IIL` and `AIDA` are example
names for local folders. Use your own names consistently across tools.

## Setup

1. Add the hook to `~/.zshrc` (I have it there behind a guard):

   ```sh
   if (( $+commands[direnv] )); then
     eval "$(direnv hook zsh)"
   fi
   ```

2. Keep the keys **outside every project**, readable only by you, with **one
   file per value**. Each Azure resource is a key set with its own folder:

   ```text
   ~/.config/secrets/azure/          (mode 700)
   ├── IIL/                          one folder per Azure resource
   │   ├── openai-endpoint           https://<resource>.services.ai.azure.com/openai/v1
   │   ├── openai-base-url           usually the same as openai-endpoint
   │   ├── openai-api-key            (mode 600)
   │   ├── anthropic-endpoint        https://<resource>.services.ai.azure.com/anthropic/v1
   │   └── anthropic-api-key         (mode 600)
   └── AIDA/
       └── ...the same five files
   ```

   One value per file lets direnv (below) and OpenCode ([chapter 3](03-opencode.md)) read the
   **same** key files, so each key is stored exactly once. Write the files
   without a trailing newline:

   ```sh
   mkdir -m 700 -p ~/.config/secrets/azure ~/.config/secrets/azure/IIL
   cd ~/.config/secrets/azure/IIL
   (umask 077
    printf '%s' 'https://<resource>.services.ai.azure.com/openai/v1' > openai-endpoint
    cp openai-endpoint openai-base-url
    printf '%s' 'https://<resource>.services.ai.azure.com/anthropic/v1' > anthropic-endpoint)
   ```

   Then copy the OpenAI key in the Azure portal and run:

   ```sh
   (umask 077; pbpaste | tr -d '\n' > openai-api-key)
   ```

   Copy the Anthropic key, and run this one separately (pasting both lines at
   once would write the same key twice):

   ```sh
   (umask 077; pbpaste | tr -d '\n' > anthropic-api-key)
   ```

   `use azure` (below) expects all five files. For a resource without one of
   the models, list the files that exist instead:
   `use azure IIL openai-endpoint openai-base-url openai-api-key`.

3. Install the helpers. direnv loads every file in `~/.config/direnv/lib/`
   before each `.envrc`, and `use <name>` calls the function `use_<name>`:

   ```sh
   mkdir -p ~/.config/direnv/lib
   cp examples/direnv-lib/azure.sh examples/direnv-lib/secrets.sh ~/.config/direnv/lib/
   ```

   `use azure IIL` reads `~/.config/secrets/azure/IIL/` and exports the standard
   names that scripts and SDKs expect (`AZURE_OPENAI_ENDPOINT`,
   `AZURE_OPENAI_API_KEY`, and so on) from that set only. The other set's keys
   never reach the project's environment. direnv also watches the key files, so
   a rotated key is picked up on the next prompt. Both helpers warn when a
   secrets file is readable by other users.

   Every exported key reaches every process the shell starts, including
   OpenCode, which reads its own keys from the files anyway. If a project's
   scripts need only some of them, list those files:
   `use azure IIL openai-base-url openai-api-key`.

   Other tokens (Hugging Face, Kaggle, and so on) go in a second file,
   `~/.config/secrets/tokens.env` (see
   [`examples/tokens.env.example`](https://github.com/NUCATS-D3/code-setup/blob/main/examples/tokens.env.example)).
   `use secrets tokens HF_TOKEN KAGGLE_API_TOKEN` exports only the names you list.

4. In each project, the `.envrc` then names a key set instead of holding keys.
   See [`examples/envrc.example`](https://github.com/NUCATS-D3/code-setup/blob/main/examples/envrc.example):

   ```sh
   # ~/projects/feinberg/copal/.envrc
   use azure AIDA
   use secrets tokens HF_TOKEN
   export MLFLOW_EXPERIMENT_NAME="copal"
   ```

5. Approve it. direnv will not load a new or changed `.envrc` until you do:

   ```sh
   direnv allow
   ```

## Layout I use

- `~/.config/secrets/azure/<SET>/` holds every Azure key, and
  `~/.config/secrets/tokens.env` every other token. They are the only files to
  edit when a key is rotated.
- `~/projects/.envrc` says `use azure IIL`, the default for everything under `~/projects`.
- A project on a different resource (for example `~/projects/feinberg/copal`)
  has its own `.envrc` with `use azure AIDA`.

direnv loads only the **nearest** `.envrc`, so a project-level file replaces the
parent instead of adding to it. To inherit the parent's variables and change
only a few, start the child file with `source_up`:

```sh
# a project that keeps the parent's settings but uses the other resource
source_up
use azure AIDA
```

## Rules

- **Never put a key in a project's `.envrc`.** Keys go in the secrets file
  (mode 600, outside any repository); `.envrc` only says which set to use. Still
  add `.envrc` to `.gitignore`.
- **One place to rotate.** When a key leaks or expires, change it in the secrets
  file. Copies in old `.envrc` files, chat logs, or servers are what make rotation
  hard.
- Agents can read files and environment variables. Give them keys you could
  revoke without much trouble, and tell them in `AGENTS.md` never to print
  secret values.

**Demo:** use [`examples/direnv-demo`](https://github.com/NUCATS-D3/code-setup/tree/main/examples/direnv-demo), which holds only fake
values, so no real key appears on screen. Its folders show a parent `.envrc`, a
folder that uses the parent's, one that inherits with `source_up`, and one that
replaces it. Its README has the script; `show-env.sh` prints the values in each
folder.
