#!/usr/bin/env python3
"""Submit a GCP Batch job with enforced labels + guardrails. Stdlib only.

  submit.py --ticket eo-2035 --workload ts-blend --command 'python x.py' [--machine n2-highmem-16]
            [--image URI] [--env K=V ...] [--tasks N --parallelism P] [--max-run-s 7200] [--no-spot]
            [--label k=v ...] [--dry-run]

Every task gets $RUN_ID, $OUT_URI (gs://.../runs/<run-id>/), $BATCH_TASK_INDEX. Prints the run-id and job name.
Refuses to submit when a required label is missing, the machine type is not allow-listed, or caps are exceeded.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time, uuid
from pathlib import Path

RESERVED = {"agent", "orchestrator", "run-id", "owner"}
CFG = json.load(open(Path(__file__).resolve().parent.parent / "config.json"))
TICKET = re.compile(r"^[A-Za-z][A-Za-z0-9]+-[0-9]+$")
LBL = re.compile(r"[^a-z0-9_-]")


def lab(v, n=63):
    return LBL.sub("-", str(v).lower())[:n].strip("-") or "x"


def owner_label():
    """Owner = email from $REMOTE_BATCH_OWNER or the nearest secrets/user.json or local/user.json (untracked, never committed); refuse if absent."""
    em = os.environ.get("REMOTE_BATCH_OWNER")
    if not em:
        for d in Path(__file__).resolve().parents:
            f = next((d / s / "user.json" for s in ("secrets", "local") if (d / s / "user.json").exists()), None)
            if f:
                em = json.load(open(f)).get("email"); break
    if not em: sys.exit("REFUSED: owner unknown: set email in secrets/user.json (or REMOTE_BATCH_OWNER)")
    return lab(em.split("@")[0])


def die(m):
    sys.exit(f"REFUSED: {m}")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ticket"); a.add_argument("--workload")
    a.add_argument("--command", required=True); a.add_argument("--image", default=CFG["default_image"])
    a.add_argument("--machine", default="n2-highmem-16")
    a.add_argument("--env", action="append", default=[]); a.add_argument("--label", action="append", default=[])
    a.add_argument("--tasks", type=int, default=1); a.add_argument("--parallelism", type=int, default=1)
    a.add_argument("--max-run-s", type=int, default=7200); a.add_argument("--no-spot", action="store_true")
    a.add_argument("--max-retries", type=int, default=0); a.add_argument("--dry-run", action="store_true")
    a = a.parse_args()

    extra = dict(kv.split("=", 1) for kv in a.label)
    if "ticket" in extra or "workload" in extra: die("use --ticket / --workload (not --label) for ticket and workload")
    if a.ticket and not TICKET.match(a.ticket): die(f"--ticket {a.ticket!r} is not a Jira key like EO-2035")
    bad = RESERVED & set(extra)
    if bad: die(f"labels {sorted(bad)} are reserved (set by this skill, cannot be overridden)")
    labels = {**{k: lab(v) for k, v in extra.items()}, "agent": "claude", "orchestrator": "claude-remote-batch"}
    if a.ticket: labels["ticket"] = lab(a.ticket)
    if a.workload: labels["workload"] = lab(a.workload)
    for k in CFG["required_labels"]:
        if k not in labels: die(f"missing required label '{k}' (pass --{k} / --label {k}=...)")
    if a.machine not in CFG["allowed_machine_types"]: die(f"machine {a.machine} not in {CFG['allowed_machine_types']}")
    if a.max_run_s > CFG["max_run_duration_s"]: die(f"max-run-s {a.max_run_s} > cap {CFG['max_run_duration_s']}")
    if a.tasks > CFG["max_tasks"] or a.parallelism > CFG["max_parallelism"]: die("tasks/parallelism over cap")
    spot = CFG["default_spot"] and not a.no_spot

    run_id = f"{lab(labels['workload'], 30)}-{time.strftime('%y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
    labels["run-id"] = run_id
    labels["machine"] = a.machine
    labels["provisioning"] = "spot" if spot else "standard"
    labels["owner"] = owner_label()  # from local/user.json, not the active gcloud account
    out_uri = f"gs://{CFG['bucket']}/{CFG['runs_prefix']}/{run_id}/"
    env = {"RUN_ID": run_id, "OUT_URI": out_uri, **dict(kv.split("=", 1) for kv in a.env)}

    spec = {
        "taskGroups": [{"taskCount": a.tasks, "parallelism": a.parallelism, "taskSpec": {
            "runnables": [{"container": {"imageUri": a.image, "entrypoint": "/bin/bash", "commands": ["-c", a.command]}}],
            "environment": {"variables": env},
            "maxRunDuration": f"{a.max_run_s}s", "maxRetryCount": a.max_retries}}],
        "allocationPolicy": {
            "instances": [{"policy": {"machineType": a.machine, "provisioningModel": "SPOT" if spot else "STANDARD"}}],
            "serviceAccount": {"email": CFG["service_account"]},
            # org policy forbids external IPs; subnet needs Private Google Access (GCS, gcr.io)
            "network": {"networkInterfaces": [{"network": CFG["network"], "subnetwork": CFG["subnetwork"], "noExternalIpAddress": True}]},
            "labels": labels},
        "labels": labels,
        "logsPolicy": {"destination": "CLOUD_LOGGING"},
    }
    if a.dry_run:
        print(json.dumps(spec, indent=1)); return
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(spec, f)
    r = subprocess.run(["gcloud", "batch", "jobs", "submit", run_id, "--location", CFG["region"], "--project", CFG["project"],
                        "--config", f.name, "--format", "value(name,status.state)"], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr)
    # durable record of what was submitted (cost attribution + audit)
    subprocess.run(["gcloud", "storage", "cp", f.name, out_uri + "submitted.json", "--quiet"], capture_output=True)
    print(json.dumps({"run_id": run_id, "job": run_id, "out_uri": out_uri, "machine": a.machine, "spot": spot, "labels": labels}))


main()
