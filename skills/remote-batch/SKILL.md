---
name: remote-batch
description: Run heavy/long jobs (model training, tuning sweeps, big experiments) remotely on GCP Batch instead of the local PC, with enforced cost-attribution labels, guardrails (machine allow-list, duration caps, Spot) and a poll/collect loop; also a dedicated-VM mode (scripts/vm.py) for interactive/long experiments in their own spawned Claude session, deleted afterwards. Use whenever a task is too CPU/RAM-heavy for the laptop, needs to run several things in parallel, or the user says "run it remotely", "on GCP", "on batch", "offload".
context: fork
agent: haiku-runner
---

# remote-batch

Claude orchestrates locally; compute runs on GCP Batch (ephemeral VM, auto-deleted). Config: `config.json` in this skill dir (project, region, bucket, SA, allow-lists, caps, billing table). **Never bypass `scripts/submit.py`** -- it is the only way jobs are submitted, because it is what guarantees labels and caps.

## Workflow
0. **Verify the ticket exists (mandatory, before any submit/create).** Call Atlassian `getJiraIssue` for the key; if it is not found or already Done, stop and ask the user for a valid, open key. The scripts only check the key format (`EO-2035`), they cannot reach Jira.
1. **Size it.** Estimate peak RAM from data (rows x cols x 4B x ~3 for copies). Pick `--machine` from `config.allowed_machine_types`. Don't guess low: Cloud Run OOM'd at 32Gi on a 5M x 634 float32 workload (needs ~50GB).
2. **Stage inputs/code to GCS** under `gs://<bucket>/<runs_prefix>/_inputs/<workload>/` (code as `.tgz`, data parquet). Needs only `gcloud storage cp`. Prefer reading data from GCS/BigQuery in the job over copying from the laptop.
3. **Stage runner:** `gcloud storage cp ~/.claude/skills/remote-batch/scripts/runner.py gs://<bucket>/<runs_prefix>/_inputs/runner.py`.
4. **Dry run first:** `python3 ~/.claude/skills/remote-batch/scripts/submit.py --ticket <jira-key> --workload <short-name> --machine <type> --command '<cmd>' --dry-run` and eyeball labels/machine/caps.
5. **Submit** (same command without `--dry-run`). Container command pattern (image needs `gcsfs`; the ms-score image has it):
   ```
   --command 'python -c "import gcsfs;gcsfs.GCSFileSystem().get(\"<bucket>/<prefix>/_inputs/runner.py\",\"/tmp/r.py\")" && CODE_URI=gs://.../code.tgz IN_URIS=gs://.../a.parquet=>data/a.parquet RUN_CMD="python exp.py" python /tmp/r.py'
   ```
   Or pass `--env CODE_URI=... --env IN_URIS=... --env RUN_CMD=...` and `--command` just the bootstrap. Write outputs to `/work/out/`. Fan-out: `--tasks N --parallelism P`; use `$BATCH_TASK_INDEX` to pick the shard (e.g. DSP list index).
6. **Wait without polling in-context:** run `scripts/wait.sh <run-id>` with `run_in_background`; it exits when the job is terminal. Do not loop `describe` calls yourself.
7. **Collect:** `gcloud storage cat $OUT_URI/status-0.json` (rc, run_s, peak_rss_gb), `log-0.txt`, results. On failure read `gcloud logging read 'resource.type="batch.googleapis.com/Job" AND labels.job_uid=...' --limit 40`, or the status events printed by wait.sh. `rc=-9`/`247` = OOM: resize and rerun.
8. **Report:** include run-id, machine and `run_s` in the final report. Cost is attributed via labels in the org billing export (not queried by this skill).

## What submit.py enforces
- Labels on the job AND the VM/disks (`allocationPolicy.labels`): `agent=claude`, `orchestrator=claude-remote-batch`, `ticket`, `workload`, `run-id`, `owner`, `machine`, `provisioning`, plus any `--label k=v`. `agent`, `orchestrator`, `run-id`, `owner` are reserved (`--label` for them is refused); `owner` is taken from the `email` in the nearest untracked `secrets/user.json` or `local/user.json` (or `$REMOTE_BATCH_OWNER`), not the active gcloud account; refused if neither exists. `ticket` (Jira key like EO-2035, existence verified by Claude via `getJiraIssue` before the run (the script only checks the format)) and `workload` are required and only settable via `--ticket`/`--workload`; missing or malformed => refused.
- Machine type must be allow-listed; `--max-run-s` <= cap; tasks/parallelism <= caps; Spot by default (`--no-spot` for non-restartable work; Spot can be preempted -- checkpoint or use `--max-retries`).
- Fixed service account (least privilege, set in config). Inputs/outputs only under the configured bucket prefix.
- Writes `submitted.json` to `$OUT_URI` as an audit record.

## Ask the user before
- Enabling `batch.googleapis.com` or any API, creating buckets/SAs/IAM, raising caps or editing `config.json`, using `--no-spot` with machines > 16 vCPU, or anything writing to prod buckets/registries.
- Non-Batch services (BigQuery scans, Cloud Run) still need labels: `bq query --label agent:claude --label orchestrator:claude-remote-batch --label ticket:<k>`.

## Setup
One-time setup, permissions and human-facing docs: `README.md`. If a submit fails on IAM/API errors, stop and tell the user (see README).

## Tracking spend (billing export)
Rows appear in the org export ~5-9 h after the usage hour (p50 4.7 h, p99 8.8 h); always filter `_PARTITIONTIME`; treat a day as final after ~2-3 days. The skill guarantees every job/VM (and VM disk) carries `orchestrator=claude-remote-batch`, `run-id`, `ticket` (validated Jira key, only via `--ticket`), `workload`, `owner`, `machine`, `provisioning`. `orchestrator` is the unique key; `agent` is shared with Vertex agents, so never filter on it alone.
```sql
select project.id,
       (select value from unnest(labels) where key='ticket') ticket,
       (select value from unnest(labels) where key='run-id') run_id,
       coalesce((select value from unnest(labels) where key='machine'),
                (select value from unnest(system_labels) where key='compute.googleapis.com/machine_spec'),
                regexp_extract(sku.description, r'- (\w+) Instance'),
                if(starts_with(sku.description, 'Workbench'), 'workbench', 'unlabeled')) machine,
       min(date(usage_start_time)) first_date,
       max(date(usage_start_time)) last_date,
       round(sum(cost),2) cost
from `shared-infrastructure-200017.billing_info.gcp_billing_export_v1_01AB2F_9FCBDE_8469AF`
where _PARTITIONTIME >= TIMESTAMP(DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY))
  and exists (select 1 from unnest(labels) where key='orchestrator' and value='claude-remote-batch')
group by all order by cost desc
```
For a roll-up per ticket or machine, drop `run_id` from the select and add `count(distinct (select value from unnest(labels) where key='run-id')) runs`. Add `sku.description` to split core/RAM/disk. Not covered by labels: Networking egress, Cloud Logging, GCS storage (bucket-level).

## Dedicated VM mode (spawned session, VM deleted afterwards)
Use when the experiment needs a shell (iterate, install libs, long run) rather than a fire-and-forget Batch job. Works without the Batch IAM: needs only `compute.instances.create` and IAP SSH (config `vm.project/zone`).
1. **Spawn:** start a new Claude session (`start_session`, fresh) whose brief says: experiment goal, ticket, machine size, "use `~/.claude/skills/remote-batch` `vm.py` only", "you MUST delete the VM when done", and "report run-id + wall time".
2. **Create:** `python3 scripts/vm.py create --ticket <key> --workload <name> --machine n2-highmem-16 [--max-hours 6] [--no-spot]` -> prints run-id and ssh command. Enforced: reserved labels (`agent`, `orchestrator`, `run-id`, `owner`), required `ticket`/`workload`, machine allow-list, `--max-hours` <= `vm.max_vm_hours`, Spot by default, labels on VM **and boot disk** (instance labels don't propagate to disks), plus `machine` and `provisioning` labels.
3. **Work:** `gcloud compute ssh cvm-<run-id> --zone <z> --project <p> --tunnel-through-iap`; `scp` data in (VM SA has no bucket access); run detached (`nohup ... &`), check via short ssh calls. Copy results back to the laptop BEFORE deleting.
4. **Delete (mandatory):** `python3 scripts/vm.py delete <run-id>` (VM + disks; only works on skill-created VMs). Safety net: the VM self-deletes at `--max-hours`, so results not copied by then are lost. `vm.py list` shows live skill VMs; check it at the end of every session.
5. **Ledger:** `ledger.jsonl` records create/delete with machine, spot and lifetime for the cost check below.

## Verify a run's cost
Query in `README.md` ("Verify a run's cost"): compare billed core/RAM usage units with the ledger lifetime (`vm.py` writes `ledger.jsonl`). Core units ~ vCPU x hours; RAM units ~ GiB x hours.
