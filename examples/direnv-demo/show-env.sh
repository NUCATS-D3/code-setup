#!/bin/sh
# Print the demo variables in the current shell. Only use this in the demo
# folders: elsewhere it would print your real keys.
case "$PWD" in
  */direnv-demo|*/direnv-demo/*) ;;
  *) echo "Run this inside examples/direnv-demo; it would print real keys elsewhere." >&2; exit 1 ;;
esac
for name in DEMO_LEVEL AZURE_OPENAI_ENDPOINT AZURE_OPENAI_API_KEY HF_TOKEN; do
  eval "value=\${$name-<unset>}"
  # DEMO_LEVEL is a label for the folder, never a secret; other values must look fake.
  case "$name:$value" in
    DEMO_LEVEL:* | *:"<unset>" | *:fake-* | *:*.example.invalid/* | *:*direnv-demo*) ;;
    *) value="<set outside the demo; hidden>" ;;
  esac
  printf '%-22s %s\n' "$name" "$value"
done
