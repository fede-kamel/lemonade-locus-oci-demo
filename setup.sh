#!/usr/bin/env bash
# Registers Oracle Cloud Infrastructure Generative AI with a running Lemonade
# server, pulls the local model the demo uses, and registers the router
# collection in router-policy.json that picks between the two.
#
# Requires a `lemonade` build that has `cloud install --model`
# (https://github.com/lemonade-sdk/lemonade/pull/4501), and LEMONADE_OCI_API_KEY
# exported in the environment of `lemond`, not only in this shell.
set -euo pipefail

OCI_REGION="${OCI_REGION:-us-chicago-1}"
LOCAL_MODEL="${LOCAL_MODEL:-Qwen3.5-2B-GGUF}"
CLOUD_MODELS="${CLOUD_MODELS:-openai.gpt-4.1-mini}"
LEMONADE_URL="${LEMONADE_URL:-http://localhost:13305}"

model_flags=()
for id in ${CLOUD_MODELS}; do
    model_flags+=(--model "${id}")
done

lemonade pull "${LOCAL_MODEL}"
lemonade cloud install oci \
    --base-url "https://inference.generativeai.${OCI_REGION}.oci.oraclecloud.com/openai/v1" \
    "${model_flags[@]}"
lemonade cloud list

# The policy names both models, so it is registered last. Edit it to match if
# LOCAL_MODEL or CLOUD_MODELS are changed.
curl -fsS -X POST "${LEMONADE_URL}/api/v1/pull" \
    -H "Content-Type: application/json" \
    --data-binary "@$(dirname "$0")/router-policy.json"
echo
