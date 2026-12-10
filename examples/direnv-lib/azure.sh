# Install as ~/.config/direnv/lib/azure.sh; direnv loads it before every .envrc.
#
# use azure <SET>
#   Export the standard AZURE_* names from ~/.config/secrets/azure/<SET>/ (or
#   $AZURE_SECRETS_DIR/<SET>/), which holds one file per value:
#     openai-endpoint  openai-base-url  openai-api-key
#     anthropic-endpoint  anthropic-api-key
#   OpenCode reads the same key files with {file:...}, so each key is stored once.
#   Only the chosen set reaches the environment, and no key is written into a
#   project's .envrc.
use_azure() {
  local set=${1:?usage: use azure <SET>, e.g. use azure IIL}
  local dir=${AZURE_SECRETS_DIR:-$HOME/.config/secrets/azure}/$set
  if [[ ! -d $dir ]]; then
    log_error "use azure: no key set at $dir"
    return 1
  fi
  local name file var
  for name in openai-endpoint openai-base-url openai-api-key anthropic-endpoint anthropic-api-key; do
    file=$dir/$name
    var=AZURE_$(tr 'a-z-' 'A-Z_' <<<"$name")
    if [[ ! -s $file ]]; then
      log_error "use azure: $file is missing or empty"
      continue
    fi
    watch_file "$file"
    export "$var=$(<"$file")"
  done
  # Older tools read the Foundry key; it is the same key as the Anthropic one.
  export AZURE_FOUNDRY_API_KEY=${AZURE_ANTHROPIC_API_KEY:-}
}
