#!/bin/bash
# wait.sh <run-id>  -- block until the Batch job is terminal; exit 0 on SUCCEEDED, 1 otherwise. Run with run_in_background.
set -u
C="$(cd "$(dirname "$0")/.." && pwd)/config.json"
P=$(python3 -c "import json;print(json.load(open('$C'))['project'])"); R=$(python3 -c "import json;print(json.load(open('$C'))['region'])")
while :; do
  s=$(gcloud batch jobs describe "$1" --location "$R" --project "$P" --format="value(status.state)" 2>/dev/null)
  case "$s" in
    SUCCEEDED) echo "$1 SUCCEEDED"; exit 0;;
    FAILED|CANCELLED|DELETION_IN_PROGRESS) echo "$1 $s"
      gcloud batch jobs describe "$1" --location "$R" --project "$P" --format="value(status.statusEvents.description)" | tail -5; exit 1;;
  esac
  sleep 45
done
