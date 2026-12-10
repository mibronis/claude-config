# remote-batch

Lets Claude run heavy jobs (model training, sweeps, big experiments) on GCP instead of your laptop, with cost attribution and guardrails enforced by the scripts. Claude's instructions are in `SKILL.md`; this file is for humans.

## Two modes
- **Batch job** (`scripts/submit.py`): fire-and-forget container job on GCP Batch, VM auto-deleted. Needs the Batch IAM below.
- **Dedicated VM** (`scripts/vm.py`): a Spot VM you or a spawned Claude session works in over IAP SSH, deleted afterwards (`vm.py delete <run-id>`). Needs only `compute.instances.create` and IAP.

## Using it
Ask Claude, e.g. "run this on GCP, ticket EO-1234" or "create a dedicated VM for EO-1234". Claude checks that the Jira ticket exists and is open, sizes the machine, then submits through the scripts. Every job/VM gets labels `agent=claude`, `orchestrator=claude-remote-batch`, `ticket`, `workload`, `run-id`, `owner`, `machine`, `provisioning` (VM disks too).

## Before first use
- `gcloud auth login` with your OpenX account and access to the project in `config.json`.
- **Owner label:** put your email in `secrets/user.json` at the claude-config repo root (untracked; copy from `secrets.example/`), or `local/user.json`: `{"email": "<your-openx-email>"}`. In `exchange-analytics-agent-context`, `python scripts/session_start.py` creates it from `git config user.email` (check it is your OpenX address). Alternatively `export REMOTE_BATCH_OWNER=<your-openx-email>`. Without either the scripts refuse to run. The label is the part before `@` (`<local-part>`).
- Never put your email in tracked files (`scripts/check_repo.py` fails the PR).
- Review `config.json` (project, region, bucket, allowed machine types, caps). Changing caps or the allow-list needs a reviewed change.
- Optional: suggested Claude permissions in `references/permissions.md`.

## One-time setup (admin, per project)
- `gcloud services enable batch.googleapis.com --project <project>`
- Job SA `claude-batch-job@<project>` (config.json `service_account`; every job runs as it, never the default compute SA). Needs: `roles/batch.agentReporter` + `roles/logging.logWriter` (project), `roles/storage.objectAdmin` on the runs bucket (prefix-conditioned), read on the image registry, plus BigQuery roles only if jobs query BQ. Project-level grants need an admin.
- Submitter roles: `roles/batch.jobsEditor`, `roles/iam.serviceAccountUser` on the job SA, `roles/storage.objectAdmin` on the bucket.
- Budget with label filter `orchestrator=claude-remote-batch` (unique key; `agent` is shared with Vertex agents), alerts at 50/90/100%.
- Claude permissions: see `references/permissions.md`.

## Tracking spend and verifying cost
**Dashboard:** [Claude remote-job usage & cost](https://datastudio.google.com/s/mV0WfXC51Hc) (Looker Studio).

See the query in `SKILL.md` ("Tracking spend"). Billing-export rows lag usage by ~5-9 h. The EO-2070 Dataform table `claude_remote_jobs_cost_hourly` has the same data hourly for dashboards (needs read access on the billing export for the Dataform service accounts, INFS-2696).

### Verify a run's cost (labels -> billing table)
After the export lag (hours; partition filter required) compare billed cost with expected = `hourly rate x lifetime` from the ledger. Core, RAM and disk SKUs all carry the run's labels. Per-unit effective prices (us-central1, 2026-11): N2 core $0.0202/h (Spot $0.0095), N2 RAM $0.00271/GiB-h (Spot $0.00127), E2 core $0.0140, E2 RAM $0.00187.
```sql
select (select value from unnest(labels) where key='run-id') run_id,
       (select value from unnest(labels) where key='machine') machine,
       sku.description, round(sum(usage.amount_in_pricing_units),2) usage_units,
       round(sum(cost),3) cost, round(sum(cost + ifnull((select sum(c.amount) from unnest(credits) c),0)),3) cost_net,
       min(usage_start_time) first_hour, max(usage_end_time) last_hour
from `shared-infrastructure-200017.billing_info.gcp_billing_export_v1_01AB2F_9FCBDE_8469AF`
where _PARTITIONTIME >= TIMESTAMP(DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY))
  and exists (select 1 from unnest(labels) where key='run-id' and value = '<run-id>')
group by 1,2,3 order by cost desc
```
Core usage units ~ vCPU x lifetime hours; RAM units ~ GiB x hours. If those don't match the ledger lifetime, the VM ran longer/shorter than recorded. Disk SKUs only appear if the disk was labeled (vm.py does it). Not covered: egress/Networking, Logging.

## Troubleshooting
- `REFUSED: owner unknown`: see "Before first use".
- `REFUSED` on ticket: key must look like `EO-2035`; the scripts check format only, Claude checks Jira.
- Org policy forbids external IPs: VMs/jobs use no external IP; the subnet needs Private Google Access.
- Spot preemption: use `--max-retries` or checkpoint; `--no-spot` for non-restartable work.
- A VM left running: `python3 scripts/vm.py list`, then `delete <run-id>`. VMs also self-delete at `--max-hours`.
