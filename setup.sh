#!/usr/bin/env bash
# Registers Oracle Cloud Infrastructure Generative AI with a running Lemonade
# server and pulls the local model the demo uses.
#
# Requires a `lemonade` build that has `cloud install --model`
# (https://github.com/lemonade-sdk/lemonade/pull/4501), and LEMONADE_OCI_API_KEY
# exported in the environment of `lemond`, not only in this shell.
set -euo pipefail

OCI_REGION="${OCI_REGION:-us-chicago-1}"
LOCAL_MODEL="${LOCAL_MODEL:-Qwen3.5-2B-GGUF}"
CLOUD_MODELS="${CLOUD_MODELS:-openai.gpt-4.1-mini}"

model_flags=()
for id in ${CLOUD_MODELS}; do
    model_flags+=(--model "${id}")
done

lemonade pull "${LOCAL_MODEL}"
lemonade cloud install oci \
    --base-url "https://inference.generativeai.${OCI_REGION}.oci.oraclecloud.com/openai/v1" \
    "${model_flags[@]}"
lemonade cloud list
