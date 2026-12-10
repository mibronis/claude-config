#!/usr/bin/env python3
"""Dedicated per-experiment VM with enforced labels. Stdlib only.

  vm.py create --ticket eo-2035 --workload ts-blend [--machine n2-highmem-16] [--max-hours 6] [--no-spot] [--disk-gb 150]
  vm.py list
  vm.py delete <run-id>          # deletes VM + disks, appends to ledger.jsonl, prints lifetime + billing SQL hint

Labels are set on the VM AND its disks (instance labels do not propagate to disks). The VM auto-DELETEs at
--max-hours (cap in config.vm.max_vm_hours) so a forgotten VM cannot bill indefinitely: copy results off before that.
SSH: gcloud compute ssh cvm-<run-id> --zone <zone> --project <project> --tunnel-through-iap
"""
import argparse, json, os, re, subprocess, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.load(open(ROOT / "config.json")); V = CFG["vm"]
LEDGER = ROOT / "ledger.jsonl"
RESERVED = {"agent", "orchestrator", "run-id", "owner"}
TICKET = re.compile(r"^[A-Za-z][A-Za-z0-9]+-[0-9]+$")
LBL = re.compile(r"[^a-z0-9_-]")
G = ["--project", V["project"], "--zone", V["zone"]]


def lab(v, n=63): return LBL.sub("-", str(v).lower())[:n].strip("-") or "x"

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

def die(m): sys.exit(f"REFUSED: {m}")
def sh(*a, check=True): return subprocess.run(a, capture_output=True, text=True, check=check)
def ledger(**r): LEDGER.open("a").write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **r}) + "\n")
def fmt(d): return ",".join(f"{k}={v}" for k, v in d.items())


def create(a):
    extra = dict(kv.split("=", 1) for kv in a.label)
    if RESERVED & set(extra): die(f"labels {sorted(RESERVED & set(extra))} are reserved")
    if a.machine not in V["allowed_machine_types"]: die(f"machine {a.machine} not in {V['allowed_machine_types']}")
    if a.max_hours > V["max_vm_hours"]: die(f"--max-hours {a.max_hours} > cap {V['max_vm_hours']}")
    if not (a.ticket and a.workload): die("--ticket and --workload are required")
    if not TICKET.match(a.ticket): die(f"--ticket {a.ticket!r} is not a Jira key like EO-2035")
    if "ticket" in extra or "workload" in extra: die("use --ticket / --workload (not --label)")
    run_id = f"{lab(a.workload, 30)}-{time.strftime('%y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
    spot = not a.no_spot
    labels = {**{k: lab(v) for k, v in extra.items()}, "agent": "claude", "orchestrator": "claude-remote-batch",
              "ticket": lab(a.ticket), "workload": lab(a.workload), "run-id": run_id, "owner": owner_label(),
              "machine": a.machine, "provisioning": "spot" if spot else "standard"}
    name = f"cvm-{run_id}"
    cmd = ["gcloud", "compute", "instances", "create", name, *G, "--machine-type", a.machine,
           "--image-family", V["image_family"], "--image-project", V["image_project"],
           "--boot-disk-size", f"{a.disk_gb}GB", "--boot-disk-type", "pd-balanced", "--scopes", "cloud-platform",
           "--network", V["network"], "--subnet", V["subnet"], "--labels", fmt(labels),
           "--max-run-duration", f"{int(a.max_hours*3600)}s", "--instance-termination-action", "DELETE"]
    if spot: cmd += ["--provisioning-model", "SPOT"]
    if a.dry_run: print(" ".join(cmd)); return
    r = sh(*cmd, check=False)
    if r.returncode: sys.exit(r.stderr)
    sh("gcloud", "compute", "disks", "add-labels", name, *G, "--labels", fmt({k: v for k, v in labels.items() if k != "provisioning"}))
    ledger(event="create", run_id=run_id, name=name, machine=a.machine, spot=spot, max_hours=a.max_hours, ticket=labels["ticket"])
    print(f"run-id: {run_id}\nvm: {name}\nssh: gcloud compute ssh {name} {' '.join(G)} --tunnel-through-iap\n"
          f"auto-deletes after {a.max_hours}h; delete with: vm.py delete {run_id}")


def find(run_id):
    r = sh("gcloud", "compute", "instances", "list", "--project", V["project"],
           "--filter", f"labels.orchestrator=claude-remote-batch AND labels.run-id={run_id}", "--format", "json")
    return json.loads(r.stdout)


def delete(a):
    vms = find(a.run_id)
    if not vms: die(f"no skill-created VM with run-id {a.run_id} (only orchestrator=claude-remote-batch VMs can be deleted here)")
    vm = vms[0]; zone = vm["zone"].rsplit("/", 1)[1]
    life_h = (datetime.now(timezone.utc) - datetime.fromisoformat(vm["creationTimestamp"])).total_seconds() / 3600
    sh("gcloud", "compute", "instances", "delete", vm["name"], "--project", V["project"], "--zone", zone, "--delete-disks=all", "--quiet")
    ledger(event="delete", run_id=a.run_id, name=vm["name"], machine=vm["machineType"].rsplit("/", 1)[1], approx_lifetime_h=round(life_h, 2))
    print(f"deleted {vm['name']} (~{life_h:.2f} h since creation); cost: run the SKILL.md 'Verify a run' SQL for run-id {a.run_id} after the export lag")


def lst(a):
    print(sh("gcloud", "compute", "instances", "list", "--project", V["project"], "--filter", "labels.orchestrator=claude-remote-batch",
             "--format", "table(name,zone.basename(),machineType.basename(),status,labels.run-id,creationTimestamp)").stdout)


p = argparse.ArgumentParser(); s = p.add_subparsers(dest="c", required=True)
c = s.add_parser("create"); c.add_argument("--ticket"); c.add_argument("--workload"); c.add_argument("--machine", default="n2-highmem-16")
c.add_argument("--max-hours", type=float, default=6); c.add_argument("--no-spot", action="store_true"); c.add_argument("--disk-gb", type=int, default=V["default_disk_gb"])
c.add_argument("--label", action="append", default=[]); c.add_argument("--dry-run", action="store_true"); c.set_defaults(f=create)
d = s.add_parser("delete"); d.add_argument("run_id"); d.set_defaults(f=delete)
l = s.add_parser("list"); l.set_defaults(f=lst)
a = p.parse_args(); a.f(a)
