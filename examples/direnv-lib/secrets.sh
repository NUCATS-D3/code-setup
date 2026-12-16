# Install as ~/.config/direnv/lib/secrets.sh; direnv loads it before every .envrc.
#
# use secrets <file> NAME...
#   Read ~/.config/secrets/<file>.env (or $SECRETS_DIR/<file>.env) and export
#   only the listed variables. Other values in the file never reach the
#   environment, and no secret is written into a project's .envrc.
#   A listed name missing from the file is unset, not inherited from the shell,
#   and the function returns 1 after exporting the rest.
#   Example: use secrets tokens HF_TOKEN KAGGLE_API_TOKEN
use_secrets() {
  local file=${1:?usage: use secrets <file> NAME...}
  shift
  if (($# == 0)); then
    log_error "use secrets: name at least one variable to export from $file"
    return 1
  fi
  local path=${SECRETS_DIR:-$HOME/.config/secrets}/$file.env
  # Watch even a missing file, so creating it reloads the environment.
  watch_file "$path"
  if [[ ! -r $path ]]; then
    log_error "use secrets: cannot read $path"
    return 1
  fi
  if [[ -n $(find -L "$path" -prune \( -perm -g=r -o -perm -o=r \)) ]]; then
    log_error "use secrets: $path is readable by other users; run chmod 600 $path"
  fi
  local exports status=0
  exports=$(
    local names=()
    for name in "$@"; do
      if [[ $name =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
        names+=("$name")
      else
        printf 'log_error %q\n' "use secrets: not a variable name: $name"
        echo status=1
      fi
    done
    # Only values from the file count, not ones inherited from the shell.
    unset ${names[@]+"${names[@]}"}
    # Whatever the file prints must not reach the eval below, and error messages
    # (a stray space or ; in a value) would show part of a secret in the terminal.
    # shellcheck disable=SC1090
    if ! . "$path" >/dev/null 2>&1; then
      printf 'log_error %q\n' "use secrets: $path did not load cleanly; check its syntax"
      echo status=1
    fi
    for name in ${names[@]+"${names[@]}"}; do
      if [[ -z ${!name:-} ]]; then
        printf 'log_error %q\n' "use secrets: $name is not set in $path"
        printf 'unset %s\n' "$name"
        echo status=1
        continue
      fi
      printf 'export %s=%q\n' "$name" "${!name}"
    done
  )
  eval "$exports"
  return "$status"
}
