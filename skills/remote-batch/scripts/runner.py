#!/usr/bin/env python3
"""Generic in-container runner (needs gcsfs in the image). Env:
  CODE_URI   gs:// .tgz extracted into /work           (optional)
  IN_URIS    comma list of gs://src[=>relative/dst]    (optional; dst under /work, default basename)
  RUN_CMD    shell command run in /work
  OUT_DIR    dir (relative to /work) uploaded to $OUT_URI after the run (default: out)
  OUT_URI, RUN_ID, BATCH_TASK_INDEX   set by submit.py / Batch
Always writes $OUT_URI/status-<task>.json {rc, run_s, total_s, peak_rss_gb} and the combined log, even on failure."""
import json, os, resource, subprocess, sys, tarfile, time
import gcsfs

fs, W, t0 = gcsfs.GCSFileSystem(), "/work", time.time()
os.makedirs(W, exist_ok=True)
task = os.environ.get("BATCH_TASK_INDEX", "0"); out_uri = os.environ["OUT_URI"].rstrip("/")
if os.environ.get("CODE_URI"):
    fs.get(os.environ["CODE_URI"], "/tmp/code.tgz"); tarfile.open("/tmp/code.tgz").extractall(W)
for item in filter(None, os.environ.get("IN_URIS", "").split(",")):
    src, _, dst = item.partition("=>"); dst = os.path.join(W, dst or os.path.basename(src))
    os.makedirs(os.path.dirname(dst), exist_ok=True); fs.get(src, dst)
t1 = time.time()
p = subprocess.run(os.environ["RUN_CMD"], shell=True, cwd=W, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, executable="/bin/bash")
print(p.stdout[-4000:], flush=True)
with fs.open(f"{out_uri}/log-{task}.txt", "w") as f: f.write(p.stdout)
od = os.path.join(W, os.environ.get("OUT_DIR", "out"))
if os.path.isdir(od): fs.put(od, f"{out_uri}/", recursive=True)
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1048576  # KB -> GB on linux
with fs.open(f"{out_uri}/status-{task}.json", "w") as f:
    json.dump({"rc": p.returncode, "run_s": round(time.time() - t1), "total_s": round(time.time() - t0), "peak_rss_gb": round(peak, 1)}, f)
sys.exit(p.returncode)
