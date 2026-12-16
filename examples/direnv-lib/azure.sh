# Install as ~/.config/direnv/lib/azure.sh; direnv loads it before every .envrc.
#
# use azure <SET> [NAME...]
#   Export the standard AZURE_* names from ~/.config/secrets/azure/<SET>/ (or
#   $AZURE_SECRETS_DIR/<SET>/), which holds one file per value:
#     openai-endpoint  openai-base-url  openai-api-key
#     anthropic-endpoint  anthropic-api-key
#   OpenCode reads the same key files with {file:...}, so each key is stored once.
#   Only the chosen set reaches the environment, and no key is written into a
#   project's .envrc.
#   With no NAMEs, all five are exported. Every exported key reaches every
#   process the shell starts, so list only the files a project's scripts need,
#   e.g. use azure IIL openai-base-url openai-api-key
#   The AZURE_* names not exported are unset, so none is left over from the
#   parent environment. A missing, empty or unreadable file is an error: its name is unset
#   and the function returns 1 after exporting the rest. Under direnv's strict_env,
#   that return stops the rest of the .envrc; write `use azure IIL || true` to carry on.
use_azure() {
  local set=${1:?usage: use azure <SET> [NAME...], e.g. use azure IIL}
  shift
  local dir=${AZURE_SECRETS_DIR:-$HOME/.config/secrets/azure}/$set
  local all=(openai-endpoint openai-base-url openai-api-key anthropic-endpoint anthropic-api-key)
  local name file var value status=0
  # Watch the set even before it exists, so creating it reloads the environment.
  watch_file "$dir"
  if [[ ! -d $dir ]]; then
    log_error "use azure: no key set at $dir"
    for name in "${all[@]}"; do
      unset "AZURE_$(tr 'a-z-' 'A-Z_' <<<"$name")"
    done
    unset AZURE_FOUNDRY_API_KEY
    return 1
  fi
  # -L checks the target of a symlinked file or folder, not the link itself.
  if [[ -n $(find -L "$dir" -prune \( -perm -g=r -o -perm -g=x -o -perm -o=r -o -perm -o=x \)) ]]; then
    log_error "use azure: $dir is open to other users; run chmod 700 $dir"
  fi
  local wanted=("$@")
  ((${#wanted[@]})) || wanted=("${all[@]}")
  for name in "${wanted[@]}"; do
    if [[ " ${all[*]} " != *" $name "* ]]; then
      log_error "use azure: unknown name $name (expected one of: ${all[*]})"
      status=1
    fi
  done
  for name in "${all[@]}"; do
    var=AZURE_$(tr 'a-z-' 'A-Z_' <<<"$name")
    unset "$var"
    [[ " ${wanted[*]} " == *" $name "* ]] || continue
    file=$dir/$name
    # Watch even a missing file, so creating it reloads the environment.
    watch_file "$file"
    if [[ ! -s $file || ! -r $file ]]; then
      log_error "use azure: $file is missing, empty or unreadable"
      status=1
      continue
    fi
    if [[ -n $(find -L "$file" -prune \( -perm -g=r -o -perm -o=r \)) ]]; then
      log_error "use azure: $file is readable by other users; run chmod 600 $file"
    fi
    value=$(<"$file")
    export "$var=${value%$'\r'}" # a file saved with Windows line endings
  done
  # Older tools read the Foundry key; it is the same key as the Anthropic one.
  if [[ -n ${AZURE_ANTHROPIC_API_KEY:-} ]]; then
    export AZURE_FOUNDRY_API_KEY=$AZURE_ANTHROPIC_API_KEY
  else
    unset AZURE_FOUNDRY_API_KEY
  fi
  return "$status"
}
