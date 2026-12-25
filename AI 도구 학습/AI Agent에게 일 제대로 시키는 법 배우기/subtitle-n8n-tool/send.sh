#!/usr/bin/env bash
# Usage: ./send.sh <webhook-url> <korean.txt> [output-dir]
# Sends the memo text to the n8n webhook and saves <name>.ko.srt / .en.srt / .zh.srt.
set -euo pipefail

url="${1:?webhook url}"
file="${2:?korean txt file}"
outdir="${3:-.}"
name="$(basename "${file%.*}")"

resp="$(curl -sS --fail-with-body -X POST "$url" \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @"$file")"

mkdir -p "$outdir"
for lang in ko en zh; do
  printf '%s' "$resp" | jq -er ".$lang" > "$outdir/$name.$lang.srt"
  echo "saved $outdir/$name.$lang.srt"
done
