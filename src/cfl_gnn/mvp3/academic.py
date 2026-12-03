"""Small S2 research batch: real root/label calls, existing S1 audits, no deployment."""

import argparse
import importlib.metadata
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .audit import AuditPolicy
from .collection import collect_attempt
from .contract import digest, load_bundle, load_json, require
from .journal import AttemptStore, durable_json, scan_journal
from .native import NativePermit, NativeSession

REPOSITORY = Path(__file__).resolve().parents[3]
EXECUTION_ROOT = Path("/home/vrrcelestino/cfl-gurobi-gnn-mvp30")
STAGES = ("root_relaxation", "incumbent")
ACK = "AUTHOR_APPROVES_S2_REAL_CALLS_AND_NO_UNDECLARED_GUROBI_SESSIONS"
TERMINAL = {
    "COMPLETED",
    "CANCELLED",
    "FAILED",
    "TIMEOUT",
    "OUT_OF_MEMORY",
    "NODE_FAIL",
    "PREEMPTED",
    "BOOT_FAIL",
    "DEADLINE",
    "REVOKED",
}


def prepare(output, aliases, stage, source_commit, *, python, data_root, account, qos):
    """Generate at most two primary calls; no SDK import or scheduler request."""
    require(stage in STAGES, "S2 accepts root or incumbent preparation only")
    require(
        0 < len(aliases) <= 2 and len(set(aliases)) == len(aliases),
        "Select one or two distinct parents",
    )
    require(re.fullmatch(r"[0-9a-f]{40}", source_commit), "Source commit required")
    for value in (account, qos):
        require(re.fullmatch(r"[A-Za-z0-9_-]+", value), "Invalid Slurm association")
    output = Path(output).resolve()
    require(
        output.is_relative_to(EXECUTION_ROOT / "runs"),
        "Use the dedicated runs directory",
    )
    require(output != EXECUTION_ROOT / "runs", "Use a new batch subdirectory")
    bundle = load_bundle(REPOSITORY / "configs/mvp3/v1")
    selected = []
    for alias in aliases:
        matches = [
            row for row in bundle["catalogue"]["parents"] if row["alias"] == alias
        ]
        require(len(matches) == 1, "Unknown parent alias")
        parent = dict(matches[0])
        paths = list(Path(data_root).rglob(parent["original_id"] + ".lp.gz"))
        require(len(paths) == 1, "Unique original input not found")
        require(
            paths[0].stat().st_size == parent["stored_bytes"],
            "Input size differs from the catalogue",
        )
        selected.append((parent, paths[0].resolve()))
    output.mkdir(parents=True, exist_ok=False)
    cells = []
    for parent, path in selected:
        resource = dict(
            bundle["contract"]["resources"]["solver_profiles"][parent["family"]]
        )
        name = parent["alias"] + "-" + stage
        cell = {
            "name": name,
            "parent": parent,
            "stage": stage,
            "input": str(path),
            "resources": resource,
        }
        folder = output / name
        folder.mkdir()
        cell["script"] = str(folder / "job.sbs")
        command = [
            str(python),
            "-I",
            "-B",
            str(REPOSITORY / "scripts/mvp3/collect_s2.py"),
            "worker",
            str(output),
            name,
        ]
        lines = [
            "#!/bin/bash",
            f"#SBATCH --job-name=s2-{name}",
            f"#SBATCH --account={account}",
            f"#SBATCH --qos={qos}",
            f"#SBATCH --partition={resource['node_class']}",
            "#SBATCH --nodes=1",
            "#SBATCH --ntasks=1",
            "#SBATCH --cpus-per-task=64",
            "#SBATCH --threads-per-core=2",
            "#SBATCH --exclusive",
            f"#SBATCH --mem={resource['memory_GiB']}G",
            "#SBATCH --time=12:00:00",
            "#SBATCH --no-requeue",
            f"#SBATCH --chdir={output}",
            f"#SBATCH --output={folder}/slurm-%j.out",
            f"#SBATCH --error={folder}/slurm-%j.err",
            "set -euo pipefail",
            "umask 077",
            "exec srun --nodes=1 --ntasks=1 --cpus-per-task=64 --threads-per-core=2 --cpu-bind=threads "
            + shlex.join(command),
        ]
        Path(cell["script"]).write_text(
            "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
        )
        cells.append(cell)
    plan = {
        "schema_version": "mvp3-s2-academic-v1",
        "source_commit": source_commit,
        "batch": str(output),
        "python": str(python),
        "stage": stage,
        "cells": cells,
        "parameters": dict(bundle["contract"]["solver"]["profiles"][stage]),
        "maximum_native_calls": len(cells),
        "calls_are_within_primary_177": True,
        "maximum_own_queued_jobs": 2,
        "automatic_retry": False,
        "created_utc": datetime.now(timezone.utc).isoformat(),
    }
    durable_json(output / "plan.json", plan)
    return plan


def validate_plan(plan, batch):
    bundle = load_bundle(REPOSITORY / "configs/mvp3/v1")
    require(plan["batch"] == str(Path(batch).resolve()), "Wrong batch directory")
    require(
        re.fullmatch(r"[0-9a-f]{40}", plan["source_commit"]), "Source commit required"
    )
    cells = plan["cells"]
    require(
        0 < len(cells) <= 2 and plan["maximum_native_calls"] == len(cells),
        "Batch call budget changed",
    )
    require(
        len({c["parent"]["original_id"] for c in cells}) == len(cells),
        "Repeated parent",
    )
    require(
        plan["stage"] in STAGES
        and plan["parameters"]
        == bundle["contract"]["solver"]["profiles"][plan["stage"]],
        "Scientific profile changed",
    )
    for cell in cells:
        parent = cell["parent"]
        require(
            parent in bundle["catalogue"]["parents"], "Parent differs from catalogue"
        )
        require(
            cell["stage"] == plan["stage"]
            and cell["name"] == parent["alias"] + "-" + plan["stage"],
            "Cell/stage mismatch",
        )
        require(
            cell["resources"]
            == bundle["contract"]["resources"]["solver_profiles"][parent["family"]],
            "Resource profile changed",
        )
        require(
            Path(cell["script"]) == Path(batch) / cell["name"] / "job.sbs",
            "Wrong job script",
        )
        require(
            Path(cell["input"]).name == parent["original_id"] + ".lp.gz",
            "Wrong original input",
        )


def source_identity(source_commit):
    require(
        load_json(REPOSITORY / "source.json")["source_commit"] == source_commit,
        "Transferred source differs from the approved batch",
    )


def worker_runtime(plan):
    require(sys.flags.isolated == 1, "Use isolated Python to avoid user-site Gurobi13")
    require(
        os.environ.get("SLURM_JOB_ID")
        and os.environ.get("SLURM_CPUS_PER_TASK") == "64",
        "Run inside the reviewed 64-CPU allocation",
    )
    require(
        str(Path(sys.executable)) == plan["python"],
        "Use the reviewed supplementary interpreter",
    )
    require(
        Path(os.environ.get("GRB_LICENSE_FILE", "")).is_file(),
        "Set the existing Linux license path",
    )
    source_identity(plan["source_commit"])


def disposition(stage, native):
    """A valid root may end INTERRUPTED; a label needs the audited target gap."""
    observer = native["native"]["observer"]
    if observer["failure"] is not None:
        return "capture_failure"
    if stage == "root_relaxation":
        audit = native.get("root_audit")
        return (
            "accepted_feature"
            if observer["root_captured"] and audit and audit["status"] == "qualified"
            else "root_unavailable_or_invalid"
        )
    audit = native.get("final_audit")
    gap = native["native"]["native_gap"]["value"]
    if not audit or audit["status"] != "qualified":
        return "incumbent_unavailable_or_invalid"
    return (
        "accepted_label"
        if gap is not None and 0 <= gap <= 0.0001
        else "audited_incumbent_above_label_gap"
    )


def worker(batch, name, *, api=None):
    """One approved original model, one optimize, and the existing independent audit."""
    batch = Path(batch)
    plan, release = load_json(batch / "plan.json"), load_json(batch / "release.json")
    require(
        release["acknowledgement"] == ACK
        and release["approval_reference"] != "PENDING_AUTHOR_CLI_RELEASE",
        "Explicit scientific CLI release required",
    )
    require(plan["source_commit"] == release["source_commit"], "Source binding differs")
    require(
        release["plan_sha256"] == digest(plan), "Approved batch configuration changed"
    )
    validate_plan(plan, batch)
    worker_runtime(plan)
    cell = next(c for c in plan["cells"] if c["name"] == name)
    require(
        cell["stage"] in STAGES and cell["stage"] == plan["stage"], "S2 stage mismatch"
    )
    bundle_path = REPOSITORY / "configs/mvp3/v1"
    bundle = load_bundle(bundle_path)
    require(
        plan["parameters"] == bundle["contract"]["solver"]["profiles"][cell["stage"]],
        "Scientific profile changed",
    )
    require(
        any(p == cell["parent"] for p in bundle["catalogue"]["parents"]),
        "Parent differs from the frozen catalogue",
    )
    require(
        cell["resources"]
        == bundle["contract"]["resources"]["solver_profiles"][cell["parent"]["family"]],
        "Resource profile changed",
    )
    folder = batch / name
    binding = {
        "source_commit": plan["source_commit"],
        "mode": "primary",
        "input_sha256": cell["parent"]["stored_sha256"],
        "key": {
            "parent_id": cell["parent"]["original_id"],
            "stage": cell["stage"],
            "method": None,
            "seed": 42,
            "attempt": batch.name + "-" + name,
        },
    }
    store = AttemptStore(
        folder / "attempt",
        binding,
        event_limit=1000000,
        artifact_bytes_limit=8 * 1024**3,
        candidate_limit=1,
    )
    outcome = "worker_failure"
    try:
        if api is None:
            import gurobipy as api
        durable_json(
            folder / "environment.json",
            {
                "python": sys.version,
                "executable": sys.executable,
                "gurobi_native": list(api.gurobi.version()),
                "package_versions": {
                    n: importlib.metadata.version(n)
                    for n in ("gurobipy", "numpy", "psutil", "jsonschema")
                },
                "job_id": os.environ["SLURM_JOB_ID"],
                "node": os.environ.get("SLURMD_NODENAME"),
                "affinity_logical_cpus": len(os.sched_getaffinity(0))
                if hasattr(os, "sched_getaffinity")
                else None,
                "source_commit": plan["source_commit"],
            },
        )
        permit = NativePermit(
            plan["source_commit"],
            cell["parent"]["stored_sha256"],
            release["approval_reference"],
            "primary",
        )
        with NativeSession(
            api,
            cell["input"],
            permit,
            store,
            plan["parameters"],
            AuditPolicy(),
            bundle_path=bundle_path,
        ) as session:
            native = session.optimize_once()
            outcome = disposition(cell["stage"], native)
    except Exception as error:
        durable_json(
            store.folder / "worker-error.json",
            {
                "binding_sha256": store.binding_sha256,
                "exception_type": type(error).__name__,
                "phase": "S2_native_or_audit",
                "automatic_retry": False,
            },
        )
        raise
    finally:
        store.close(outcome)
    collected = collect_attempt(store.folder)
    report = cell_report(cell, collected, store.folder)
    durable_json(folder / "result.json", report)
    return report


def cell_report(cell, evidence, folder):
    native = evidence["native_result"]
    roots = [
        frame for frame in scan_journal(folder)["frames"] if frame.get("root_vector")
    ]
    return {
        "cell": cell["name"],
        "parent_id": cell["parent"]["original_id"],
        "stage": cell["stage"],
        "disposition": disposition(cell["stage"], native),
        "native_returns": evidence["observed_native_returns"],
        "native_status": native["native"]["native_status"],
        "runtime": native["native"]["native_runtime"],
        "gap": native["native"]["native_gap"],
        "model_identity": native["identity"],
        "root_point": roots[0] if roots else None,
        "final_point": native["native"].get("final_vector"),
        "root_audit": native["root_audit"],
        "final_audit": native["final_audit"],
        "dataset_acceptance": "pending_batch_coverage_review",
    }


def client(argv, folder, label, environment):
    with (
        (folder / (label + ".stdout.log")).open("xb") as out,
        (folder / (label + ".stderr.log")).open("xb") as err,
    ):
        completed = subprocess.run(
            argv,
            cwd=folder,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            timeout=60,
            check=False,
        )
    require(
        completed.returncode == 0, "Slurm client failed; preserve logs, do not resubmit"
    )
    return (folder / (label + ".stdout.log")).read_text().strip()


def accounting(raw, job):
    rows = [line.split("|") for line in raw.splitlines() if line.strip()]
    matches = [row for row in rows if row[0] == job]
    require(len(matches) <= 1, "Ambiguous parent accounting")
    if not matches:
        return None
    row = matches[0]
    require(len(row) >= 7, "Incomplete accounting row")
    state = row[1].split()[0].rstrip("+")
    return (
        {
            "job_id": job,
            "state": state,
            "exit_code": row[2],
            "elapsed_seconds": row[3],
            "allocated_TRES": row[4],
            "nodes": row[5],
            "MaxRSS": row[6],
        }
        if state in TERMINAL
        else None
    )


def collect(batch, scheduler=None):
    """No solver import. Missing/failed cells remain explicit, never fabricated."""
    batch = Path(batch)
    plan = load_json(batch / "plan.json")
    validate_plan(plan, batch)
    rows = []
    for cell in plan["cells"]:
        folder = batch / cell["name"]
        row = {
            "cell": cell["name"],
            "parent_id": cell["parent"]["original_id"],
            "stage": cell["stage"],
            "accepted": False,
        }
        if (folder / "result.json").exists():
            result = load_json(folder / "result.json")
            evidence = collect_attempt(folder / "attempt")
            require(
                evidence["binding"]["key"]["parent_id"] == row["parent_id"]
                and evidence["binding"]["key"]["stage"] == row["stage"],
                "Cross-cell result",
            )
            require(
                evidence["binding"]["source_commit"] == plan["source_commit"]
                and evidence["binding"]["input_sha256"]
                == cell["parent"]["stored_sha256"],
                "Cross-source or input result",
            )
            require(
                evidence["observed_native_returns"] == 1
                and evidence["worker_terminal_present"],
                "Missing complete native return",
            )
            expected = disposition(cell["stage"], evidence["native_result"])
            require(
                result == cell_report(cell, evidence, folder / "attempt"),
                "Result differs from native evidence",
            )
            row.update(result)
            state = (scheduler or {}).get(cell["name"])
            if state is not None:
                environment = load_json(folder / "environment.json")
                require(
                    environment["job_id"] == state["job_id"],
                    "Result belongs to another scheduler job",
                )
            row["scheduler"] = state
            row["accepted"] = (
                expected in ("accepted_feature", "accepted_label")
                and state is not None
                and state["state"] == "COMPLETED"
                and state["exit_code"] == "0:0"
            )
            if not row["accepted"]:
                row["missing_reason"] = (
                    "scientific_disposition_or_terminal_accounting_not_accepted"
                )
        else:
            row["disposition"] = "missing_or_worker_failure"
            row["scheduler"] = (scheduler or {}).get(cell["name"])
        rows.append(row)
    return {
        "schema_version": "mvp3-s2-academic-collection-v1",
        "source_commit": plan["source_commit"],
        "cells": rows,
        "accepted": sum(row["accepted"] for row in rows),
        "planned": len(rows),
        "full_S2_dataset_accepted": False,
        "automatic_retry": False,
    }


def collect_live(batch, *, run_client=client):
    """Read-only follow-up after a lost CLI session; never repeats a submission."""
    batch = Path(batch)
    plan = load_json(batch / "plan.json")
    output = batch / (
        "collection-read-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    )
    output.mkdir(exist_ok=False)
    observed = {}
    for cell in plan["cells"]:
        path = batch / cell["name"] / "submission.json"
        if not path.exists():
            continue
        job = load_json(path)["job_id"]
        require(re.fullmatch(r"[1-9][0-9]*", job), "Invalid retained job ID")
        raw = run_client(
            [
                "sacct",
                "--noheader",
                "--parsable2",
                "--jobs",
                job,
                "--format=JobIDRaw,State%40,ExitCode,ElapsedRaw,AllocTRES%200,NodeList%100,MaxRSS",
            ],
            output,
            cell["name"],
            os.environ.copy(),
        )
        observed[cell["name"]] = accounting(raw, job)
    report = collect(batch, observed)
    durable_json(output / "collection.json", report)
    return {"return_file": str(output / "collection.json"), **report}


def run(
    batch,
    acknowledgement,
    approval_reference,
    *,
    run_client=client,
    wait=time.sleep,
    clock=time.monotonic,
    wait_seconds=172800,
):
    """At most two own queued jobs. Other projects are counted and never modified."""
    require(
        acknowledgement == ACK
        and approval_reference.strip()
        and approval_reference != "PENDING_AUTHOR_CLI_RELEASE",
        "Explicit S2 scientific CLI approval required",
    )
    batch = Path(batch)
    plan = load_json(batch / "plan.json")
    validate_plan(plan, batch)
    source_identity(plan["source_commit"])
    durable_json(
        batch / "release.json",
        {
            "acknowledgement": acknowledgement,
            "approval_reference": approval_reference,
            "source_commit": plan["source_commit"],
            "plan_sha256": digest(plan),
            "maximum_native_calls": len(plan["cells"]),
        },
    )
    environment = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("SBATCH_", "SRUN_"))
        and k not in ("SLURM_CLUSTERS", "SLURM_EXPORT_ENV")
    }
    jobs, terminal = {}, {}
    deadline = clock() + wait_seconds
    ordinal = 0
    try:
        while len(terminal) < len(plan["cells"]):
            require(
                clock() < deadline,
                "Monitoring window ended; retain jobs and collect later, never resubmit",
            )
            ordinal += 1
            queue = run_client(
                [
                    "squeue",
                    "--array",
                    "--noheader",
                    "--user",
                    str(os.getuid()),
                    "--format=%i|%T|%j",
                ],
                batch,
                f"queue-{ordinal}",
                environment,
            )
            lines = [line.split("|") for line in queue.splitlines() if line.strip()]
            require(
                all(
                    len(row) == 3 and re.fullmatch(r"[0-9]+(?:[_+][0-9]+)?", row[0])
                    for row in lines
                ),
                "Unreadable own queue",
            )
            active_known = {job for name, job in jobs.items() if name not in terminal}
            occupied = {row[0] for row in lines} | active_known
            available = max(0, 2 - len(occupied))
            for cell in plan["cells"]:
                name, folder = cell["name"], batch / cell["name"]
                if name not in jobs and available:
                    durable_json(
                        folder / "submission-intent.json",
                        {
                            "source_commit": plan["source_commit"],
                            "argv": ["sbatch", "--parsable", cell["script"]],
                            "maximum_native_calls": 1,
                        },
                    )
                    response = run_client(
                        ["sbatch", "--parsable", cell["script"]],
                        folder,
                        "submit",
                        environment,
                    )
                    require(
                        re.fullmatch(r"[1-9][0-9]*(?:;ufrn)?", response),
                        "Unknown submission outcome; never resubmit",
                    )
                    job = response.split(";")[0]
                    require(job not in jobs.values(), "Duplicate returned job ID")
                    durable_json(
                        folder / "submission.json",
                        {"job_id": job, "raw_response": response},
                    )
                    jobs[name] = job
                    available -= 1
                if name in jobs and name not in terminal:
                    raw = run_client(
                        [
                            "sacct",
                            "--noheader",
                            "--parsable2",
                            "--jobs",
                            jobs[name],
                            "--format=JobIDRaw,State%40,ExitCode,ElapsedRaw,AllocTRES%200,NodeList%100,MaxRSS",
                        ],
                        batch,
                        f"accounting-{name}-{ordinal}",
                        environment,
                    )
                    observed = accounting(raw, jobs[name])
                    if observed:
                        terminal[name] = observed
            if len(terminal) < len(plan["cells"]):
                wait(60)
        report = collect(batch, terminal)
        report["job_ids"] = jobs
        durable_json(batch / "collection.json", report)
        return report
    except Exception as error:
        durable_json(
            batch / "controller-error.json",
            {
                "exception_type": type(error).__name__,
                "message": str(error),
                "known_job_ids": jobs,
                "terminal": terminal,
                "do_not_resubmit": True,
                "automatic_cancel": False,
            },
        )
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("prepare")
    for name in ("output", "source-commit", "python", "data-root", "account", "qos"):
        create.add_argument("--" + name, required=True)
    create.add_argument("--aliases", nargs="+", required=True)
    create.add_argument("--stage", choices=STAGES, required=True)
    execute = sub.add_parser("run")
    execute.add_argument("batch")
    execute.add_argument("--acknowledgement", required=True)
    execute.add_argument("--approval-reference", required=True)
    child = sub.add_parser("worker")
    child.add_argument("batch")
    child.add_argument("cell")
    inspect = sub.add_parser("collect")
    inspect.add_argument("batch")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        result = prepare(
            args.output,
            args.aliases,
            args.stage,
            args.source_commit,
            python=args.python,
            data_root=args.data_root,
            account=args.account,
            qos=args.qos,
        )
    elif args.command == "run":
        result = run(args.batch, args.acknowledgement, args.approval_reference)
    elif args.command == "worker":
        result = worker(args.batch, args.cell)
    else:
        result = collect_live(args.batch)
    print(json.dumps(result, allow_nan=False))
