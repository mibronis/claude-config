# Suggested Claude permissions (settings.json, user or project scope)

allow:
- Bash(python3 ~/.claude/skills/remote-batch/scripts/*)
- Bash(~/.claude/skills/remote-batch/scripts/wait.sh *)
- Bash(gcloud batch jobs describe *)
- Bash(gcloud batch jobs list *)
- Bash(gcloud logging read *)
- Bash(gcloud storage ls *)
- Bash(gcloud storage cat *)
- Bash(gcloud storage cp *)        # tighten to the runs bucket if possible

deny:
- Bash(gcloud batch jobs submit *)   # force go through submit.py (labels + caps)
- Bash(gcloud batch jobs delete *)
- Bash(gcloud storage rm *)
- Bash(gcloud iam *)
- Bash(gcloud services *)
- Bash(gcloud compute instances *)

Note: `deny` on raw `gcloud batch jobs submit` does not stop submit.py's own internal call (the harness only matches
what Claude invokes directly). Pair with IAM: Claude's identity needs jobsEditor, the job SA stays least-privilege.
