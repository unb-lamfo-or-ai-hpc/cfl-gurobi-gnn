"""Plan, dispatch and measure the frozen CPU-only MVP3 evaluation at NPAD."""

# ruff: noqa: E402

import argparse
import gzip
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
import zipfile
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from cfl_gnn.mvp3.audit import AuditPolicy
from cfl_gnn.mvp3.contract import digest, load_bundle, load_json, require
from cfl_gnn.mvp3.evaluation import (
    CHECKPOINT_SHA256,
    GUIDANCE_SHA256,
    EvaluationStore,
    cpu_only,
    cpu_plan,
    native_gap_snapshot,
    native_start,
)
from cfl_gnn.mvp3.journal import durable_json, file_sha256, scan_journal
from cfl_gnn.mvp3.matrix import streamed_identity
from cfl_gnn.mvp3.native import NativePermit, NativeSession

BUNDLE = REPO / "configs/mvp3/v1"
S3B_ARCHIVE_SHA = "be50bd7e025e110318198f5dc3718c4d1b10001fdb75b237632cb403187cca82"
BINDINGS_SHA = "702484cbe44f4bdf3d797a7d79d3d9f4d896b1bfaf01df648fbec263aec245b6"
PREFLIGHT_SHA = "d7149b4622e9a641f924a65719f61249804820c598f8b7c64ff926aaeafdffb3"
APPROVAL = "AUTHOR_APPROVES_45_CPU_EVALUATION_CELLS_AND_DECLARED_GUROBI_SESSIONS"
ORIGINAL_LAUNCH = "c1564a9545f7f2eddec97dced283923d62d09bf9"
TERMINAL = {
    "BOOT_FAIL",
    "CANCELLED",
    "COMPLETED",
    "DEADLINE",
    "FAILED",
    "NODE_FAIL",
    "OUT_OF_MEMORY",
    "PREEMPTED",
    "REVOKED",
    "TIMEOUT",
}


def command(*args, env=None):
    return subprocess.run(
        args, text=True, check=True, capture_output=True, timeout=30, env=env
    ).stdout


def source_identity():
    manifest = REPO / "s4-source-manifest.json"
    if not manifest.is_file():
        return command("git", "-C", str(REPO), "rev-parse", "HEAD").strip(), None
    data = load_json(manifest)
    require(
        data["schema_version"] == "mvp3-s4-source-export-v1"
        and re.fullmatch(r"[0-9a-f]{40}", data["source_commit"]),
        "Invalid S4 source manifest",
    )
    expected = {
        "scripts/mvp3/run_s4_cpu.py",
        "scripts/mvp3/launch_s4_npad.sh",
        "src/cfl_gnn/__init__.py",
        "src/cfl_gnn/models/__init__.py",
        "src/cfl_gnn/models/gasse.py",
        "src/cfl_gnn/models/gasse_calibrated.py",
        "src/cfl_gnn/models/liang.py",
    }
    expected.update(path.relative_to(REPO).as_posix() for path in BUNDLE.glob("*.json"))
    expected.update(
        path.relative_to(REPO).as_posix()
        for path in (REPO / "src/cfl_gnn/mvp3").glob("*.py")
    )
    require(set(data["files"]) == expected, "Unexpected or missing S4 source files")
    for name, checksum in data["files"].items():
        require(
            file_sha256(inside(REPO, REPO / name)) == checksum,
            f"S4 source file differs: {name}",
        )
    return data["source_commit"], file_sha256(manifest)


def read_sealed(path, expected):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, f"Input hash mismatch: {path}")
    return json.loads(raw)


def inside(base, path):
    path = Path(path).resolve(strict=True)
    require(
        path.is_relative_to(base) and path != base, "Input is outside the NPAD project"
    )
    return path


def cell_dir(run, cell):
    return run / f"{cell['alias']}-{cell['method']}"


@contextmanager
def phase(records, name):
    import psutil

    process = psutil.Process()
    started = time.perf_counter()
    initial = process.memory_info().rss
    peak = initial
    finished = threading.Event()

    def sample():
        nonlocal peak
        while not finished.wait(0.25):
            peak = max(peak, process.memory_info().rss)

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    try:
        yield
    finally:
        finished.set()
        sampler.join()
        final = process.memory_info().rss
        records[name] = {
            "seconds": time.perf_counter() - started,
            "process_RSS_at_entry_bytes": initial,
            "process_RSS_at_exit_bytes": final,
            "sampled_process_peak_RSS_bytes": max(peak, final),
            "RSS_sample_period_seconds": 0.25,
        }


def inputs(config, cell):
    base = Path(config["base"])
    bindings = read_sealed(inside(base, config["inputs"]), BINDINGS_SHA)
    (item,) = (row for row in bindings["parents"] if row["alias"] == cell["alias"])
    require(
        item["original_id"] == cell["parent_id"], "Input parent differs from ledger"
    )
    return item


def read_root(base, path, expected):
    path = Path(path)
    if path.is_file():
        return read_sealed(inside(base, path), expected)
    compressed = inside(base, path.with_suffix(path.suffix + ".gz"))
    with gzip.open(compressed, "rb") as stream:
        raw = stream.read()
    require(hashlib.sha256(raw).hexdigest() == expected, "Expanded root hash differs")
    return json.loads(raw)


def prepare(args):
    base = args.base.resolve(strict=True)
    runs = inside(base, base / "runs")
    run = args.run.resolve()
    require(
        run.parent == runs and re.fullmatch(r"s4-[a-zA-Z0-9-]{1,60}", run.name),
        "Use a new s4-* directory directly within the project runs directory",
    )
    plan = cpu_plan(BUNDLE)
    require(args.approval_reference.strip(), "Author release reference is required")
    read_sealed(inside(base, args.guidance), GUIDANCE_SHA256)
    bindings = read_sealed(inside(base, args.inputs), BINDINGS_SHA)
    preflight = load_json(inside(base, args.preflight))
    require(
        digest(preflight) == PREFLIGHT_SHA and not preflight["errors"],
        "Reviewed S3 input preflight differs",
    )
    require(
        file_sha256(inside(base, args.checkpoint)) == CHECKPOINT_SHA256,
        "S3 checkpoint differs",
    )
    source_zip = inside(base, args.s3b_source_zip)
    require(file_sha256(source_zip) == S3B_ARCHIVE_SHA, "S3-B source archive differs")
    with zipfile.ZipFile(source_zip) as archive:
        for name in ("gasse.py", "gasse_calibrated.py"):
            module = f"cfl_gnn/models/{name}"
            local = (REPO / "src" / module).read_bytes().replace(b"\r\n", b"\n")
            frozen = archive.read(f"model_source/{module}").replace(b"\r\n", b"\n")
            require(local == frozen, f"Model implementation differs from S3-B: {name}")
    by_alias = {row["alias"]: row for row in preflight["parents"]}
    bound = {row["alias"]: row for row in bindings["parents"]}
    data_root = args.data_root.resolve(strict=True)
    models, roots = {}, {}
    for alias in dict.fromkeys(row["alias"] for row in plan["cells"]):
        item, reviewed = bound[alias], by_alias[alias]
        model = inside(data_root, reviewed["input_lp"])
        require(
            model.stat().st_size == item["model_input"]["stored_bytes"],
            "Input LP size differs",
        )
        root = Path(reviewed["root_vector"])
        require(str(root) == item["root_vector"]["path"], "Root mapping differs")
        inside(base, root if root.is_file() else root.with_suffix(root.suffix + ".gz"))
        models[alias], roots[alias] = str(model), str(root)
    source_commit, source_manifest_sha256 = source_identity()
    previous = (
        inside(runs, args.recover_from) if args.recover_from is not None else None
    )
    require(
        previous is None or previous.parent == runs and previous != run,
        "Recovery requires a distinct original run in the project",
    )
    run.mkdir(mode=0o700)
    durable_json(run / "plan.json", plan)
    durable_json(
        run / "config.json",
        {
            "base": str(base),
            "data_root": str(data_root),
            "inputs": str(args.inputs.resolve()),
            "guidance": str(args.guidance.resolve()),
            "checkpoint": str(args.checkpoint.resolve()),
            "s3b_source_zip": str(source_zip),
            "models": models,
            "roots": roots,
            "account": args.account,
            "qos": args.qos,
            "python": sys.executable,
            "source_commit": source_commit,
            "source_manifest_sha256": source_manifest_sha256,
            "approval_reference": args.approval_reference,
            "recover_from": str(previous) if previous is not None else None,
        },
    )
    print(
        json.dumps(
            {
                "prepared": str(run),
                "planned_cells": len(plan["cells"]),
                "jobs_submitted": 0,
            }
        )
    )


def populate_graph(matrix, identity):
    # GraphMatrix fills its arrays only as its rows are consumed.
    require(streamed_identity(matrix) == identity, "Graph matrix identity differs")
    return matrix


def guide(config, item, session, method, phases):
    if method == "B":
        return None
    base = Path(config["base"])
    with phase(phases, "root_and_binary_coordinates"):
        import numpy as np

        root_sha = item["root_vector"]["sha256"]
        root = np.asarray(
            read_root(base, config["roots"][item["alias"]], root_sha), dtype=np.float64
        )
        require(
            root.shape == (session.identity["variables"],) and np.isfinite(root).all(),
            "Invalid root vector",
        )
        mask = np.fromiter(
            (v["domain"] == "B" for v in session.matrix.variables),
            dtype=bool,
            count=len(root),
        )
        columns = np.flatnonzero(mask)
        archive = inside(base, config["s3b_source_zip"])
        require(file_sha256(archive) == S3B_ARCHIVE_SHA, "S3-B source archive differs")
        sys.path.insert(0, str(archive))
        from freeze_s3b import score, select_start

    if method == "R":
        scores = root[columns]
    else:
        with phase(phases, "graph_preparation"):
            from build_s3_graphs import GraphMatrix, encode_graph

            matrix = GraphMatrix(
                np,
                session.matrix,
                session.identity["rows"],
                session.identity["nonzeros"],
            )
            populate_graph(matrix, session.identity)
            arrays = encode_graph(
                np, matrix.variables, matrix.rhs, matrix.senses, matrix.edges, root
            )
            require(
                np.array_equal(arrays["binary_mask"], mask),
                "Graph binary order differs",
            )
            del matrix
        with phase(phases, "checkpoint_load"):
            import torch

            from cfl_gnn.models.gasse_calibrated import GasseGNN

            require(
                str(torch.__version__) == "2.7.1+cu118",
                "Use the qualified Torch version",
            )
            threads = min(32, len(os.sched_getaffinity(0)))
            torch.set_num_threads(threads)
            checkpoint = inside(base, config["checkpoint"])
            require(
                file_sha256(checkpoint) == CHECKPOINT_SHA256, "Checkpoint hash differs"
            )
            model = GasseGNN(7, 5, edge_dim=1, hidden_dim=32, num_layers=2).eval()
            model.load_state_dict(
                torch.load(checkpoint, weights_only=True, map_location="cpu"),
                strict=True,
            )
        with phase(phases, "inference"):
            scores = score(torch, model, arrays, torch.device("cpu")).astype(np.float64)
            del arrays, model
    with phase(phases, "start_selection"):
        require(len(columns) == len(scores), "Scores and original binary order differ")
        assignments = select_start(columns, scores).tolist()
    return {"assignments": assignments, "root_sha256": root_sha, "device": "cpu"}


def read_trajectory(folder, targets):
    """First native observations. Candidate certification is a separate evidence question."""
    reached = dict.fromkeys(targets)
    peak_memory = None
    for frame in scan_journal(folder)["frames"]:
        memory = frame.get("native_peak_memory_GB", {}).get("value")
        if memory is not None:
            peak_memory = max(peak_memory or 0, memory)
        snapshot = native_gap_snapshot(frame)
        if snapshot is None:
            continue
        for target in reached:
            if reached[target] is None and snapshot["gap"] <= target:
                reached[target] = snapshot
    return {str(target): value for target, value in reached.items()}, peak_memory


def worker(run, cell_id, expected_config_sha, expected_plan_sha):
    launched = time.perf_counter()
    require(
        file_sha256(run / "config.json") == expected_config_sha
        and file_sha256(run / "plan.json") == expected_plan_sha,
        "Worker release files differ",
    )
    config = load_json(run / "config.json")
    plan = cpu_plan(BUNDLE)
    require(
        load_json(run / "plan.json") == plan and sys.flags.isolated,
        "Use the frozen plan and isolated Python",
    )
    require(
        inside(Path(config["base"]), run) == run
        and source_identity()
        == (config["source_commit"], config["source_manifest_sha256"])
        and str(Path(sys.executable)) == config["python"],
        "Worker source or run scope differs",
    )
    cpu_only(os.environ)
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    (cell,) = (row for row in plan["cells"] if row["cell_id"] == cell_id)
    profile = plan["profiles"][cell["resource_profile"]]
    require(
        os.environ.get("SLURM_JOB_ID")
        and os.environ.get("SLURM_JOB_PARTITION") == profile["node_class"]
        and int(os.environ.get("SLURM_CPUS_PER_TASK", 0)) == profile["logical_CPUs"]
        and len(os.sched_getaffinity(0)) == profile["logical_CPUs"],
        "CPU allocation differs",
    )
    require(
        os.environ.get("GRB_LICENSE_FILE")
        and Path(os.environ["GRB_LICENSE_FILE"]).is_file(),
        "Point GRB_LICENSE_FILE at the existing NPAD license before submission",
    )
    folder = cell_dir(run, cell)
    catalogue = load_bundle(BUNDLE)["catalogue"]["parents"]
    (parent,) = (row for row in catalogue if row["original_id"] == cell["parent_id"])
    item = inputs(config, cell)
    lp = inside(Path(config["data_root"]), config["models"][cell["alias"]])
    method = cell["method"]
    binding = {
        "source_commit": config["source_commit"],
        "mode": "primary",
        "input_sha256": parent["stored_sha256"],
        "job_id": os.environ["SLURM_JOB_ID"],
        "key": {
            "parent_id": cell["parent_id"],
            "stage": "evaluation",
            "method": method,
            "seed": cell["seed"],
            "attempt": f"{run.name}-{folder.name}",
        },
        "frozen_start_policy_sha256": GUIDANCE_SHA256,
        "root_artifact_sha256": item["root_vector"]["sha256"],
        "predictor_sha256": CHECKPOINT_SHA256,
    }
    # A bounded set of intermediate points plus reserved storage for the terminal audit.
    store = EvaluationStore(
        folder / "attempt",
        binding,
        plan["gap_targets"],
        event_limit=1_000_000,
        artifact_bytes_limit=1024**3,
        candidate_limit=12,
    )
    phases = {}
    outcome = "worker_failure"
    try:
        import gurobipy as gp

        permit = NativePermit(
            config["source_commit"],
            parent["stored_sha256"],
            config["approval_reference"],
            "primary",
        )
        session = NativeSession(
            gp, lp, permit, store, plan["parameters"], AuditPolicy(), bundle_path=BUNDLE
        )
        with phase(phases, "original_model_read_and_admission"):
            session.__enter__()
        try:
            require(
                session.identity == item["model_identity"],
                "Evaluation model differs from S3",
            )
            artifact = guide(config, item, session, method, phases)
            with phase(phases, "start_validation_and_application"):
                session.install_start(
                    native_start(binding, session.identity, session.matrix, artifact)
                )
            del artifact
            with phase(phases, "optimize_and_terminal_audit"):
                result = session.optimize_once()
            outcome = "native_returned"
        finally:
            session.close()
    except Exception as error:
        durable_json(
            store.folder / "worker-error.json",
            {
                "binding_sha256": store.binding_sha256,
                "exception_type": type(error).__name__,
                "automatic_retry": False,
            },
        )
        raise
    finally:
        store.close(outcome)
        durable_json(
            folder / "phase-resources.json",
            {"phases": phases, "worker_seconds": time.perf_counter() - launched},
        )
    raw = result["native"]
    gaps, peak = read_trajectory(store.folder, plan["gap_targets"])
    durable_json(
        folder / "metrics.json",
        {
            "cell_id": cell_id,
            "job_id": os.environ["SLURM_JOB_ID"],
            "device": "cpu",
            "native": raw,
            "final_audit": result["final_audit"],
            "native_observed_targets": gaps,
            "target_scope": "solver_reported_first_observations_require_separate_candidate_audit",
            "native_peak_memory_GB": {
                "value": peak,
                "missing_reason": None
                if peak is not None
                else "native_memory_unavailable",
            },
            "optimization_seconds": raw["optimize_external_wall_seconds"],
            "post_optimize_audit_seconds": raw["post_optimize_audit_seconds"],
        },
    )


def slurm_states(job_ids):
    if not job_ids:
        return {}
    state = {}
    for line in command(
        "sacct", "-n", "-X", "-P", "-j", ",".join(job_ids), "-o", "JobIDRaw,State%40"
    ).splitlines():
        job, value = line.split("|", 1)
        if value.strip():
            state[job.strip()] = value.split()[0].rstrip("+")
    return state


def submission(folder):
    receipt = folder / "submission.json"
    require(
        receipt.exists() or not (folder / "submission-intent.json").exists(),
        f"Reconcile uncertain submission before continuing: {folder}",
    )
    if not receipt.exists():
        return None
    job = load_json(receipt)["job_id"]
    require(re.fullmatch(r"[1-9][0-9]*", job), f"Invalid job receipt: {receipt}")
    return job


def recovery_selection(previous, cells):
    """Reuse the original terminal cells and select only untouched or pre-optimize G cells."""
    receipts = {
        cell["cell_id"]: job
        for cell in cells
        if (job := submission(cell_dir(previous, cell))) is not None
    }
    require(len(set(receipts.values())) == len(receipts), "Duplicate original job IDs")
    while True:
        states = slurm_states(list(receipts.values()))
        active = [job for job in receipts.values() if states.get(job) not in TERMINAL]
        if not active:
            break
        print(json.dumps({"draining_original_jobs": active}), flush=True)
        time.sleep(30)

    selected, preserved, replaced = [], {}, {}
    for cell in cells:
        key = cell["cell_id"]
        job = receipts.get(key)
        if job is None:
            selected.append(cell)
            continue
        folder = cell_dir(previous, cell)
        error = folder / f"slurm-{job}.err"
        attempt = folder / "attempt"
        observed_call = any(
            (attempt / name).exists()
            for name in (
                "optimize.intent.json",
                "native-return.json",
                "native-result.json",
            )
        )
        disposition = {
            "job_id": job,
            "scheduler_state": states[job],
            "directory": str(folder),
        }
        if (
            cell["method"] == "G"
            and states[job] == "FAILED"
            and not observed_call
            and not (folder / "metrics.json").exists()
            and error.is_file()
            and "ValueError: Geometria ou atributos inválidos"
            in error.read_text(encoding="utf-8", errors="replace")
        ):
            selected.append(cell)
            replaced[key] = disposition
        else:
            preserved[key] = disposition
    return selected, preserved, replaced


def dispatch(run, external_sessions, acknowledgement):
    import fcntl

    require(
        acknowledgement == APPROVAL and external_sessions in (0, 1),
        "Current author CLI release required",
    )
    config_path, plan_path = run / "config.json", run / "plan.json"
    config = load_json(config_path)
    plan = cpu_plan(BUNDLE)
    require(load_json(plan_path) == plan, "Run ledger differs")
    require(
        source_identity()
        == (config["source_commit"], config["source_manifest_sha256"]),
        "Dispatcher source differs",
    )
    require(
        run.parent == Path(config["base"]) / "runs",
        "Run is outside the project runs directory",
    )
    if (run / "collection.json").is_file():
        print(json.dumps({"return_file": str(run / "collection.json")}))
        return
    config_sha, plan_sha = file_sha256(config_path), file_sha256(plan_path)
    lock_file = Path(config["base"]) / "runs" / "s4-dispatch.lock"
    with lock_file.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cells, preserved = plan["cells"], {}
        if config.get("recover_from"):
            previous = inside(run.parent, config["recover_from"])
            require(
                previous.parent == run.parent
                and previous != run
                and load_json(previous / "config.json")["source_commit"]
                == ORIGINAL_LAUNCH
                and load_json(previous / "plan.json") == plan,
                "Original S4 source or plan differs",
            )
            cells, preserved, replaced = recovery_selection(previous, cells)
            mapping_file = run / "recovery.json"
            mapping = {
                "original_run": str(previous),
                "preserved": preserved,
                "pre_optimize_replacements": replaced,
                "new_cells": [cell["cell_id"] for cell in cells],
            }
            if mapping_file.exists():
                require(
                    load_json(mapping_file) == mapping, "Recovery selection changed"
                )
            else:
                durable_json(mapping_file, mapping)
            print(
                json.dumps(
                    {"recovery_cells": len(cells), "preserved_cells": len(preserved)}
                ),
                flush=True,
            )
        blocks = defaultdict(list)
        for cell in cells:
            blocks[cell["block"]].append(cell)
        while True:
            receipts = [
                (cell["cell_id"], job)
                for cell in cells
                if (job := submission(cell_dir(run, cell))) is not None
            ]
            state = slurm_states([job for _, job in receipts])
            settled = {cell for cell, job in receipts if state.get(job) in TERMINAL}
            if len(settled) == len(cells):
                jobs = dict(receipts)
                jobs.update({key: row["job_id"] for key, row in preserved.items()})
                state.update(
                    {
                        row["job_id"]: row["scheduler_state"]
                        for row in preserved.values()
                    }
                )
                folders = {
                    cell["cell_id"]: (
                        Path(preserved[cell["cell_id"]]["directory"])
                        if cell["cell_id"] in preserved
                        else cell_dir(run, cell)
                    )
                    for cell in plan["cells"]
                }
                accounting = command(
                    "sacct",
                    "-n",
                    "-P",
                    "-j",
                    ",".join(jobs.values()),
                    "-o",
                    "JobIDRaw,JobName%32,State%40,ElapsedRaw,ExitCode,ReqMem,AllocCPUS,MaxRSS",
                )
                durable_json(
                    run / "collection.json",
                    {
                        "state": "scheduler_terminal",
                        "planned_cells": len(plan["cells"]),
                        "recovery_run": bool(config.get("recover_from")),
                        "accounting_pipe_delimited": accounting,
                        "cells": [
                            {
                                "cell_id": cell["cell_id"],
                                "job_id": jobs[cell["cell_id"]],
                                "scheduler_state": state[jobs[cell["cell_id"]]],
                                "directory": str(folders[cell["cell_id"]]),
                                "metrics_available": (
                                    folders[cell["cell_id"]] / "metrics.json"
                                ).is_file(),
                                "phase_resources_available": (
                                    folders[cell["cell_id"]] / "phase-resources.json"
                                ).is_file(),
                            }
                            for cell in plan["cells"]
                        ],
                    },
                )
                print(
                    json.dumps({"return_file": str(run / "collection.json")}),
                    flush=True,
                )
                return
            queue = set(
                command(
                    "squeue", "--array", "-h", "-u", os.environ["USER"], "-o", "%i"
                ).splitlines()
            )
            submitted = {cell for cell, _ in receipts}
            slots = dispatch_capacity(
                queue,
                {job for _, job in receipts},
                len(submitted - settled),
                external_sessions,
                plan["maximum_active_cells"],
            )
            for block in blocks.values():
                if slots <= 0:
                    break
                next_cell = next(
                    (cell for cell in block if cell["cell_id"] not in settled), None
                )
                if next_cell and next_cell["cell_id"] not in submitted:
                    submit_cell(run, config, plan, next_cell, config_sha, plan_sha)
                    slots -= 1
            time.sleep(30)


def dispatch_capacity(queue, owned_jobs, active, external_sessions, maximum):
    # Reserve slots for other jobs in the account conservatively, including queued jobs.
    return max(
        0,
        min(
            10 - len(queue),
            maximum - len(queue - owned_jobs) - external_sessions - active,
        ),
    )


def submit_cell(run, config, plan, cell, config_sha, plan_sha):
    require(
        os.environ.get("GRB_LICENSE_FILE")
        and Path(os.environ["GRB_LICENSE_FILE"]).is_file(),
        "Set the existing NPAD license path before submission",
    )
    folder = cell_dir(run, cell)
    folder.mkdir(exist_ok=True, mode=0o700)
    profile = plan["profiles"][cell["resource_profile"]]
    cpus = profile["logical_CPUs"]
    call = shlex.join(
        [
            "srun",
            "--nodes=1",
            "--ntasks=1",
            f"--cpus-per-task={cpus}",
            "--threads-per-core=2",
            "--cpu-bind=threads",
            config["python"],
            "-I",
            "-B",
            str(Path(__file__).resolve()),
            "worker",
            str(run),
            cell["cell_id"],
            config_sha,
            plan_sha,
        ]
    )
    durable_json(
        folder / "submission-intent.json",
        {"cell_id": cell["cell_id"], "plan_sha256": plan_sha},
    )
    raw = command(
        "sbatch",
        "--parsable",
        "--no-requeue",
        "--exclusive",
        "--nodes=1",
        "--ntasks=1",
        "--threads-per-core=2",
        f"--partition={profile['node_class']}",
        f"--cpus-per-task={cpus}",
        f"--mem={profile['memory_GiB']}G",
        "--time=12:00:00",
        f"--account={config['account']}",
        f"--qos={config['qos']}",
        f"--job-name=cfl-s4-{folder.name}",
        f"--output={folder}/slurm-%j.out",
        f"--error={folder}/slurm-%j.err",
        f"--wrap=umask 077; unset CUDA_VISIBLE_DEVICES; exec {call}",
        env={
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("SBATCH_", "SRUN_"))
            and key not in {"SLURM_CLUSTERS", "SLURM_EXPORT_ENV"}
        },
    ).strip()
    job = raw.split(";", 1)[0]
    require(re.fullmatch(r"[1-9][0-9]*", job), "Ambiguous Slurm submission response")
    durable_json(folder / "submission.json", {"job_id": job, "raw_response": raw})
    print(json.dumps({"cell": cell["cell_id"], "job_id": job}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    sub.add_parser("plan")
    installation = sub.add_parser("prepare")
    for name in (
        "base",
        "run",
        "data-root",
        "inputs",
        "preflight",
        "guidance",
        "checkpoint",
        "s3b-source-zip",
    ):
        installation.add_argument(f"--{name}", type=Path, required=True)
    for name in ("account", "qos", "approval-reference"):
        installation.add_argument(f"--{name}", required=True)
    installation.add_argument("--recover-from", type=Path)
    launch = sub.add_parser("dispatch")
    launch.add_argument("run", type=Path)
    launch.add_argument("--external-sessions", type=int, required=True)
    launch.add_argument("--acknowledgement", required=True)
    native = sub.add_parser("worker")
    native.add_argument("run", type=Path)
    native.add_argument("cell")
    native.add_argument("config_sha256")
    native.add_argument("plan_sha256")
    args = parser.parse_args()
    if args.operation == "plan":
        if (REPO / "s4-source-manifest.json").is_file():
            source_identity()
        print(json.dumps(cpu_plan(BUNDLE), indent=2))
    elif args.operation == "prepare":
        prepare(args)
    elif args.operation == "dispatch":
        dispatch(
            args.run.resolve(strict=True), args.external_sessions, args.acknowledgement
        )
    else:
        worker(
            args.run.resolve(strict=True),
            args.cell,
            args.config_sha256,
            args.plan_sha256,
        )


if __name__ == "__main__":
    main()
