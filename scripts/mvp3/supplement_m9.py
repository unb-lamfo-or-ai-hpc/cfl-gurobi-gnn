"""One M9 supplementary label, queued after existing CFL jobs; author CLI only."""

# ruff: noqa: E402 -- explicit isolated source bootstrap, no solver import here
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "src"))

from cfl_gnn.mvp3 import academic
from cfl_gnn.mvp3.audit import AuditPolicy
from cfl_gnn.mvp3.collection import collect_attempt
from cfl_gnn.mvp3.contract import approved_contract, digest, load_bundle, require
from cfl_gnn.mvp3.journal import AttemptStore, durable_json
from cfl_gnn.mvp3.native_m9_supplement import NativePermit, NativeSession

BASE = Path("/home/vrrcelestino/cfl-gurobi-gnn-mvp30")
BASELINE = BASE / "runs/s2-academic-faa99d433e70"
COHORT = BASELINE / "medium-labels-M0-M29-01"
PYTHON = BASE / "runs/66f6137379c6/environment-b99fa40b5b21-01/venv/bin/python"
LICENSE = "/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic"
PARENTS = ("M9",)
APPROVAL = "author-M9-supplement-12h-IF1-20261203"
POLICY = {
    "reason": "M9_canonical_rounding_capacity_leakage",
    "baseline_source": "faa99d433e70b03b00c961345a6f07ca81f60686",
    "TimeLimit": 43200,
    "IntegralityFocus": 1,
    "maximum_native_calls": 1,
    "maximum_attempts_per_parent": 1,
    "calls_are_within_primary_177": False,
}


def read(path):
    return json.loads(Path(path).read_bytes())


def profile():
    return {
        **approved_contract()["solver"]["profiles"]["incumbent"],
        "TimeLimit": 43200,
        "IntegralityFocus": 1,
    }


def source():
    value = read(REPOSITORY / "source.json")["source_commit"]
    require(re.fullmatch(r"[0-9a-f]{40}", value), "Exact transferred source required")
    return value


def previous(alias):
    require(alias == "M9", "Only M9 is admitted")
    folder = COHORT / "batch-02-M5-M9/parents/M9"
    row = read(folder / "collection.json")["cells"][0]
    native = read(folder / "M9-incumbent/attempt/native-result.json")
    require(
        not row["accepted"]
        and row["parent_id"] == "CFL_medium_instance_9"
        and row["scheduler"]["job_id"] == "2307874"
        and row["disposition"] == "incumbent_unavailable_or_invalid"
        and row["native_status"] == 9
        and row["final_audit"]["status"] == "unqualified"
        and row["final_audit"]["worst_original_row"] == "R1009"
        and row["final_audit"]["canonical_vector_sha256"]
        == "2d6764e5636115941acc0ace95645da85fcf9205a23685c004662fcff0e3b595"
        and native["native"]["observer"]["failure"] is None,
        "Original M9 receipt differs; preserve it and inspect",
    )
    return row, read(folder / "plan.json")["cells"][0]["input"]


def script(output, alias, python):
    cell = output / alias
    command = [
        str(python),
        "-I",
        "-B",
        str(Path(__file__).resolve()),
        "worker",
        str(output),
        alias,
    ]
    return "\n".join(
        [
            "#!/bin/bash",
            f"#SBATCH --job-name=s2-supp-{alias}",
            "#SBATCH --account=sxdsouza",
            "#SBATCH --qos=preempt",
            "#SBATCH --partition=intel-256",
            "#SBATCH --nodes=1",
            "#SBATCH --ntasks=1",
            "#SBATCH --cpus-per-task=64",
            "#SBATCH --threads-per-core=2",
            "#SBATCH --exclusive",
            "#SBATCH --mem=192G",
            "#SBATCH --time=14:00:00",
            "#SBATCH --no-requeue",
            f"#SBATCH --chdir={output}",
            f"#SBATCH --output={cell}/slurm-%j.out",
            f"#SBATCH --error={cell}/slurm-%j.err",
            "set -euo pipefail",
            "umask 077",
            "exec srun --nodes=1 --ntasks=1 --cpus-per-task=64 --threads-per-core=2 --cpu-bind=threads "
            + shlex.join(command),
            "",
        ]
    )


def prepare(output):
    require(
        Path(sys.executable) == PYTHON and sys.flags.isolated,
        "Use the existing isolated interpreter",
    )
    output = Path(output).resolve()
    require(
        output.is_relative_to(BASE / "runs") and output != BASE / "runs",
        "Dedicated new run required",
    )
    require(not output.exists(), "Attempt already exists; never replay")
    parents = {
        p["alias"]: p
        for p in load_bundle(REPOSITORY / "configs/mvp3/v1")["catalogue"]["parents"]
    }
    cells = []
    for alias in PARENTS:
        prior, path = previous(alias)
        require(
            prior["parent_id"] == parents[alias]["original_id"],
            "Previous parent mismatch",
        )
        cells.append(
            {
                "alias": alias,
                "parent": parents[alias],
                "input": path,
                "previous_job_id": prior["scheduler"]["job_id"],
                "previous_result": prior,
            }
        )
    output.mkdir(parents=True, exist_ok=False)
    plan = {
        "source_commit": source(),
        "baseline_source": POLICY["baseline_source"],
        "cells": cells,
        "parameters": profile(),
        "repair_policy": POLICY,
        "maximum_native_calls": 1,
        "approval_reference": APPROVAL,
        "python": str(PYTHON),
        "batch": str(output),
        "Slurm_seconds_per_job": 50400,
        "maximum_solver_hours": 12,
        "maximum_reserved_job_hours": 14,
        "automatic_retry": False,
        "queue_after_existing_CFL_jobs": True,
        "created_utc": datetime.now(timezone.utc).isoformat(),
    }
    durable_json(output / "plan.json", plan)
    for alias in PARENTS:
        (output / alias).mkdir()
        (output / alias / "job.sbs").write_text(
            script(output, alias, PYTHON), encoding="utf-8", newline="\n"
        )
    return plan


def validate(plan, output):
    require(
        plan["source_commit"] == source()
        and plan["batch"] == str(Path(output).resolve()),
        "Plan/source mismatch",
    )
    require(
        plan["parameters"] == profile() and plan["repair_policy"] == POLICY,
        "Supplementary scope changed",
    )
    require(
        tuple(c["alias"] for c in plan["cells"]) == PARENTS
        and plan["maximum_native_calls"] == 1,
        "Exactly one supplementary M9 attempt required",
    )


def worker(output, alias, *, api=None):
    output = Path(output)
    plan = read(output / "plan.json")
    validate(plan, output)
    require(
        alias in PARENTS and Path(sys.executable) == PYTHON and sys.flags.isolated,
        "Unexpected worker",
    )
    require(
        os.environ.get("SLURM_JOB_ID")
        and os.environ.get("SLURM_CPUS_PER_TASK") == "64",
        "Use the 64-CPU Slurm job",
    )
    require(
        Path(os.environ.get("GRB_LICENSE_FILE", "")).is_file(),
        "Existing Linux license path required",
    )
    queue = academic.client(
        queue_argv(), output, "worker-session-admission", os.environ
    )
    require(
        not other_cfl(parse_queue(queue), os.environ["SLURM_JOB_ID"]),
        "Another CFL job is present; stop before opening Gurobi",
    )
    running_agro = [
        r
        for r in parse_queue(queue)
        if r[2].startswith("mvp3-") and r[1] in ("RUNNING", "SUSPENDED", "COMPLETING")
    ]
    require(
        len(running_agro) <= 1,
        "Two potential Agrologistic sessions; stop before Gurobi",
    )
    cell = next(c for c in plan["cells"] if c["alias"] == alias)
    release = read(output / "release.json")
    require(
        release == {"plan_sha256": digest(plan), "approval_reference": APPROVAL},
        "Concrete CLI release mismatch",
    )
    binding = {
        "source_commit": source(),
        "mode": "m9_supplement",
        "input_sha256": cell["parent"]["stored_sha256"],
        "repair_policy": POLICY,
        "key": {
            "parent_id": cell["parent"]["original_id"],
            "stage": "incumbent",
            "method": None,
            "seed": 42,
            "attempt": output.name + "-" + alias,
        },
    }
    store = AttemptStore(
        output / alias / "attempt",
        binding,
        event_limit=1000000,
        artifact_bytes_limit=8 * 1024**3,
        candidate_limit=1,
    )
    outcome = "worker_failure"
    try:
        if api is None:
            import gurobipy as api
        permit = NativePermit(
            source(), cell["parent"]["stored_sha256"], APPROVAL, "m9_supplement"
        )
        with NativeSession(
            api,
            cell["input"],
            permit,
            store,
            plan["parameters"],
            AuditPolicy(),
            bundle_path=REPOSITORY / "configs/mvp3/v1",
        ) as session:
            native = session.optimize_once()
            outcome = academic.disposition("incumbent", native)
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
    original_cell = {
        "name": alias + "-incumbent",
        "parent": cell["parent"],
        "stage": "incumbent",
    }
    result = academic.cell_report(
        original_cell, collect_attempt(store.folder), store.folder
    )
    result.update(
        supplementary_attempt=True,
        calls_are_within_primary_177=False,
        previous_job_id=cell["previous_job_id"],
        source_commit=source(),
    )
    durable_json(output / alias / "result.json", result)


def baseline_finished():
    """Controller termination only; it does not mean accepted scientific results."""
    path = COHORT / "batch-06-M25-M29/driver-status.json"
    if not path.exists():
        return False
    require(
        read(path)["driver_exit_code"] in (0, 1),
        "Unreadable existing controller status; preserve it and inspect",
    )
    return True


def queue_argv():
    return [
        "squeue",
        "--array",
        "--noheader",
        "--user",
        str(os.getuid()),
        "--format=%i|%T|%j",
    ]


def parse_queue(raw):
    rows = [line.split("|") for line in raw.splitlines() if line.strip()]
    require(
        all(len(r) == 3 and re.fullmatch(r"[1-9][0-9]*", r[0]) for r in rows),
        "Unreadable own queue",
    )
    require(len({r[0] for r in rows}) == len(rows), "Duplicate queue IDs")
    return rows


def other_cfl(rows, own=None):
    return [r for r in rows if r[2].startswith("s2-") and r[0] != own]


def submitted_ids():
    """A complete group receipt means its old controller finished enqueuing."""
    found = set()
    for path in COHORT.glob("**/submissions.json"):
        record = read(path)
        require(isinstance(record, dict), "Unexpected cohort submission record")
        found.update(record)
    for path in BASE.glob("runs/s2-capture-repair-*/**/submission.json"):
        found.add(read(path)["job_id"])
    return found


def admission(rows, known, finished):
    cfl = other_cfl(rows)
    if len(rows) >= 10 or len(cfl) >= 5:
        return None
    if any(r[0] not in known for r in cfl):
        return None  # Existing controller is still enqueuing; do not interleave.
    if not cfl and not finished:
        return (
            None  # Between primary groups; let the already launched controller proceed.
        )
    return sorted(r[0] for r in cfl)


def held_release_check(rows, own, dependencies):
    current = {r[0] for r in other_cfl(rows, own)}
    require(
        len(rows) <= 10 and len(other_cfl(rows)) <= 5,
        "Queue limits changed; retain new job held",
    )
    require(
        any(r[0] == own and r[2] == "s2-supp-M9" and r[1] == "PENDING" for r in rows),
        "New held job identity changed",
    )
    require(
        current <= set(dependencies),
        "New CFL IDs appeared; retain new job held and inspect",
    )


def run(output, *, wait=time.sleep):
    output = Path(output)
    plan = read(output / "plan.json")
    validate(plan, output)
    status = {"driver_exit_code": 1, "automatic_retry": False}
    environment = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("SBATCH_", "SRUN_"))
        and k not in ("SLURM_CLUSTERS", "SLURM_EXPORT_ENV")
    }
    environment["GRB_LICENSE_FILE"] = LICENSE
    serial = 0

    def invoke(argv, label):
        nonlocal serial
        serial += 1
        return academic.client(argv, output, f"{label}-{serial}", environment)

    try:
        while True:
            rows = parse_queue(invoke(queue_argv(), "queue"))
            deps = admission(rows, submitted_ids(), baseline_finished())
            if deps is not None:
                break
            durable_json(
                output / f"queue-wait-{serial}.json",
                {
                    "status": "waiting_for_one_queue_slot_and_complete_group",
                    "own_jobs": len(rows),
                    "CFL_jobs": len(other_cfl(rows)),
                },
            )
            wait(30)
        durable_json(
            output / "release.json",
            {"plan_sha256": digest(plan), "approval_reference": APPROVAL},
        )
        cell = output / "M9"
        argv = ["sbatch", "--parsable", "--hold"]
        if deps:
            argv.append("--dependency=afterany:" + ":".join(deps))
        argv.append(str(cell / "job.sbs"))
        durable_json(
            cell / "submission-intent.json",
            {"argv": argv, "maximum_native_calls": 1, "dependencies": deps},
        )
        answer = invoke(argv, "submit-M9")
        require(
            re.fullmatch(r"[1-9][0-9]*(?:;ufrn)?", answer),
            "Uncertain submission; never replay",
        )
        job = answer.split(";")[0]
        durable_json(
            cell / "submission.json",
            {"job_id": job, "raw_response": answer, "dependencies": deps},
        )
        held_release_check(
            parse_queue(invoke(queue_argv(), "held-admission")), job, deps
        )
        durable_json(
            cell / "release-intent.json", {"job_id": job, "dependencies": deps}
        )
        invoke(["scontrol", "release", job], "release-own-M9")
        durable_json(cell / "released.json", {"job_id": job, "dependencies": deps})
        print(
            json.dumps(
                {
                    "job_id": job,
                    "dependencies_afterany": deps,
                    "maximum_native_calls": 1,
                }
            ),
            flush=True,
        )
        while True:
            raw = invoke(
                [
                    "sacct",
                    "--noheader",
                    "--parsable2",
                    "--jobs",
                    job,
                    "--format=JobIDRaw,State%40,ExitCode,ElapsedRaw,AllocTRES%200,NodeList%100,MaxRSS",
                ],
                "accounting-M9",
            )
            scheduler = academic.accounting(raw, job)
            if scheduler is not None:
                break
            wait(30)
        if (cell / "result.json").is_file():
            evidence = collect_attempt(cell / "attempt")
            parent = plan["cells"][0]["parent"]
            original_cell = {
                "name": "M9-incumbent",
                "parent": parent,
                "stage": "incumbent",
            }
            row = academic.cell_report(original_cell, evidence, cell / "attempt")
            roots = read(COHORT.parent / "medium-roots-M0-M29-01/medium-progress.json")
            identity = next(
                r["model_identity"]
                for r in roots["cells"]
                if r["parent_id"] == row["parent_id"]
            )
            require(
                row["model_identity"] == identity, "Supplementary label/root mismatch"
            )
        else:
            row = {
                "cell": "M9-incumbent",
                "disposition": "worker_result_unavailable",
                "native_returns": None,
            }
        row.update(
            scheduler=scheduler,
            accepted=row["disposition"] == "accepted_label"
            and scheduler["state"] == "COMPLETED"
            and scheduler["exit_code"] == "0:0",
            supplementary_attempt=True,
            attempt_directory=str(cell / "attempt"),
            calls_are_within_primary_177=False,
        )
        report = {
            "source_commit": source(),
            "repair_policy": POLICY,
            "cells": [row],
            "accepted_labels": int(row["accepted"]),
            "planned_additional_calls": 1,
            "calls_are_within_primary_177": False,
            "full_S2_dataset_accepted": False,
        }
        durable_json(cell / "collection.json", report)
        durable_json(output / "collection.json", report)
        status["driver_exit_code"] = 0
        print(
            json.dumps(
                {
                    "return_file": str(output / "collection.json"),
                    "accepted_labels": report["accepted_labels"],
                }
            ),
            flush=True,
        )
    except Exception as error:
        status.update(
            error_type=type(error).__name__,
            message=str(error),
            never_replay=True,
            possible_held_job=str(output / "M9/submission.json"),
        )
        raise
    finally:
        durable_json(output / "driver-status.json", status)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("launch", "run", "worker"))
    parser.add_argument("output", nargs="?")
    parser.add_argument("alias", nargs="?")
    args = parser.parse_args()
    if args.action == "launch":
        output = BASE / "runs" / ("s2-M9-supplement-" + source()[:12]) / "M9-12h-IF1-01"
        prepare(output)
        with (
            (output / "driver.stdout.log").open("xb") as out,
            (output / "driver.stderr.log").open("xb") as err,
        ):
            child = subprocess.Popen(
                [
                    str(PYTHON),
                    "-I",
                    "-B",
                    str(Path(__file__).resolve()),
                    "run",
                    str(output),
                ],
                cwd=output,
                stdout=out,
                stderr=err,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        receipt = {
            "controller_pid": child.pid,
            "output": str(output),
            "maximum_new_calls": 1,
            "native_seconds_per_call": 43200,
            "queued_after_existing_CFL_jobs": True,
        }
        durable_json(output / "launch.json", receipt)
        print(json.dumps(receipt), flush=True)
    elif args.action == "worker":
        worker(args.output, args.alias)
    else:
        run(args.output)


if __name__ == "__main__":
    main()
