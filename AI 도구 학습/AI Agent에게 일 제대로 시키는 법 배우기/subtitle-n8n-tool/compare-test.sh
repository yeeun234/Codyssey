#!/usr/bin/env bash
# Sends the same two inputs to a comparison webhook (n8n or Make) and saves the replies.
#   ./compare-test.sh <webhook-url> <label>
#   e.g. ./compare-test.sh http://localhost:5678/webhook/compare n8n
#        ./compare-test.sh https://hook.eu2.make.com/xxxx make
# samples/typo.txt  -> should go to the "교정 있음" path
# samples/clean.txt -> should go to the "교정 없음" path
set -euo pipefail
url="${1:?webhook url}"; label="${2:?label (n8n or make)}"
cd "$(dirname "$0")"
mkdir -p out
for name in typo clean; do
  jq -Rs '{text: .}' "samples/$name.txt" \
    | curl -sS -m 200 -X POST "$url" -H 'Content-Type: application/json' --data-binary @- \
    > "out/compare-$label-$name.json"
  printf '%s %-5s -> ' "$label" "$name"
  jq -r '"\(.status)  (corrected_count=\(.corrected_count))"' "out/compare-$label-$name.json" 2>/dev/null \
    || { echo "응답이 JSON이 아님:"; cat "out/compare-$label-$name.json"; echo; }
done
