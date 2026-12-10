# direnv demo (fake keys only)

Show how direnv loads, inherits, and unloads per-project settings without putting
real keys on screen. Every value in these `.envrc` files is fake.

```text
direnv-demo/
├── .envrc           # parent: team endpoint, key, and HF_TOKEN
├── team-default/    # no .envrc: uses the parent's
├── project-a/.envrc # source_up: inherits the parent, overrides endpoint and key
└── project-b/.envrc # no source_up: replaces the parent; HF_TOKEN is unset
```

The parent deliberately has no `source_up`, so a real `~/projects/.envrc` above
this repo is not loaded inside the demo.

## One-time setup

direnv refuses to load an `.envrc` until you approve it:

```sh
cd examples/direnv-demo
direnv allow . && direnv allow project-a && direnv allow project-b
```

## Script

```sh
cd examples/direnv-demo        # direnv: loading .../direnv-demo/.envrc
./show-env.sh                  # team endpoint and key, HF_TOKEN set

cd team-default && ../show-env.sh    # same values: nearest .envrc is the parent's
cd ../project-a && ../show-env.sh    # project-a endpoint and key; HF_TOKEN inherited
cd ../project-b && ../show-env.sh    # project-b endpoint and key; HF_TOKEN <unset>
```

Point out:

- direnv prints the **names** of the variables it changes, never their values.
- `project-b` shows that direnv loads only the nearest `.envrc`. Add `source_up`
  (as `project-a` does) to inherit from the folder above.
- Edit `project-a/.envrc` and run `cd .`: direnv blocks it until you
  `direnv allow` again. Changed files need re-approval.

`show-env.sh` only runs inside this folder, and it hides any value that isn't
one of the demo's fake values. When you leave the demo, your real `.envrc` loads
again, so don't `echo` keys on screen after that.
