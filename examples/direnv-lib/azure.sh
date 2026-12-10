# Install as ~/.config/direnv/lib/azure.sh; direnv loads it before every .envrc.
#
# use azure <SET>
#   Read ~/.config/secrets/azure.env (or $AZURE_SECRETS_FILE) and export the
#   standard AZURE_* names from its AZURE_*_<SET> variables. Only the chosen set
#   reaches the environment, and no key is ever written into a project's .envrc.
use_azure() {
  local set=${1:?usage: use azure <SET>, e.g. use azure IIL}
  local file=${AZURE_SECRETS_FILE:-$HOME/.config/secrets/azure.env}
  if [[ ! -r $file ]]; then
    log_error "use azure: cannot read $file"
    return 1
  fi
  watch_file "$file"
  local exports
  exports=$(
    # shellcheck disable=SC1090
    . "$file"
    for name in OPENAI_ENDPOINT OPENAI_BASE_URL OPENAI_API_KEY ANTHROPIC_ENDPOINT ANTHROPIC_API_KEY; do
      var="AZURE_${name}_${set}"
      if [[ -z ${!var:-} ]]; then
        echo "log_error 'use azure: $var is not set in $file'"
        continue
      fi
      printf 'export AZURE_%s=%q\n' "$name" "${!var}"
    done
  )
  eval "$exports"
  # Older tools read the Foundry key; it is the same key as the Anthropic one.
  export AZURE_FOUNDRY_API_KEY=${AZURE_ANTHROPIC_API_KEY:-}
}
