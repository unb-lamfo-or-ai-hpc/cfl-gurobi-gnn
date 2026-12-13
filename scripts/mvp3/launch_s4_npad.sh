#!/bin/bash
set -euo pipefail
umask 077

base=/home/vrrcelestino/cfl-gurobi-gnn-mvp30
stage="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
[[ "$stage" == "$base/incoming/s4-cpu-pr109-"* ]] || {
  printf '%s\n' "Install the S4 ZIP inside the dedicated project incoming directory." >&2
  exit 2
}
if [[ "$#" != 2 || "$1" != launch || ! "$2" =~ ^[01]$ ]]; then
  printf '%s\n' "Usage: bash launch_s4_npad.sh launch 0|1" >&2
  printf '%s\n' "Use 0 with no additional session reservation or 1 to reserve an additional slot." >&2
  exit 2
fi
external_sessions="$2"
run="$base/runs/s4-pr109-20261213-01"
py="$base/runs/66f6137379c6/environment-b99fa40b5b21-01/venv/bin/python"
operator="$stage/scripts/mvp3/run_s4_cpu.py"
prep="$base/runs/s3-preparation"
export GRB_LICENSE_FILE=/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic
export CUDA_VISIBLE_DEVICES=""
export OPENBLAS_NUM_THREADS=1
[[ -x "$py" && -r "$GRB_LICENSE_FILE" ]] || {
  printf '%s\n' "The qualified Python or the existing NPAD license file is unavailable." >&2
  exit 2
}
"$py" -I -B -c '
import importlib.metadata as metadata
for name in ("jsonschema", "psutil", "numpy", "torch-geometric"):
    metadata.version(name)
if metadata.version("gurobipy") != "14.0.0" or metadata.version("torch") != "2.7.1+cu118":
    raise SystemExit("The qualified Gurobi 14.0.0 and PyTorch 2.7.1+cu118 runtime is required.")
'

if [[ ! -e "$run" ]]; then
  prepare_args=(
    --base "$base"
    --run "$run"
    --data-root /home/Projeto_LAMFO_LAPPS/data/CFL
    --inputs "$base/incoming/s3-inputs-20261211/inputs.json"
    --preflight "$prep/input-preflight-20261211T175921137824Z.json"
    --guidance "$prep/s3b-2332388/guidance-freeze.json"
    --checkpoint "$prep/training-20261212-7DWkCa/ddp/best-model.pt"
    --s3b-source-zip "$base/incoming/s3b-20261213.zip"
    --account sxdsouza
    --qos preempt
    --approval-reference author-cli-pr109-s4-cpu-20261213-01
  )
  "$py" -I -B "$operator" prepare "${prepare_args[@]}"
fi
[[ -f "$run/config.json" && -f "$run/plan.json" ]] || {
  printf '%s\n' "Existing run is incomplete. Preserve it and inspect the preparation receipt." >&2
  exit 2
}
if [[ -f "$run/collection.json" ]]; then
  printf 'return_file=%s\n' "$run/collection.json"
  exit
fi
log="$(mktemp "$run/dispatcher.XXXXXXXX.log")"
dispatch_args=(
  "$run"
  --external-sessions "$external_sessions"
  --acknowledgement AUTHOR_APPROVES_45_CPU_EVALUATION_CELLS_AND_DECLARED_GUROBI_SESSIONS
)
nohup "$py" -I -B "$operator" dispatch "${dispatch_args[@]}" </dev/null >>"$log" 2>&1 &
pid=$!
sleep 1
if ! kill -0 "$pid" 2>/dev/null; then
  cat -- "$log" >&2
  wait "$pid"
  exit
fi
output_args=("$pid" "$run" "$log" "$run/collection.json")
printf 'controller_pid=%s\nrun_directory=%s\ncontroller_log=%s\nreturn_file=%s\n' "${output_args[@]}"
