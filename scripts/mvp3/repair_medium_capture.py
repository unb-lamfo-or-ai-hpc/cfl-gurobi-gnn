"""Two supplementary label attempts after the existing cohort; author CLI only."""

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
from cfl_gnn.mvp3.native_capture_v2 import NativePermit, NativeSession

BASE = Path("/home/vrrcelestino/cfl-gurobi-gnn-mvp30")
BASELINE = BASE / "runs/s2-academic-faa99d433e70"
COHORT = BASELINE / "medium-labels-M0-M29-01"
PYTHON = BASE / "runs/66f6137379c6/environment-b99fa40b5b21-01/venv/bin/python"
LICENSE = "/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic"
PARENTS = ("M2", "M3")
APPROVAL = "author-capture-repair-M2-M3-12h-20261202"
POLICY = {
    "reason": "CaptureLimit/mandatory_point_event_limit",
    "baseline_source": "faa99d433e70b03b00c961345a6f07ca81f60686",
    "TimeLimit": 43200,
    "maximum_native_calls": 2,
    "maximum_attempts_per_parent": 1,
    "calls_are_within_primary_177": False,
}


def read(path):
    return json.loads(Path(path).read_bytes())


def profile():
    return {
        **approved_contract()["solver"]["profiles"]["incumbent"],
        "TimeLimit": 43200,
    }


def source():
    value = read(REPOSITORY / "source.json")["source_commit"]
    require(re.fullmatch(r"[0-9a-f]{40}", value), "Exact transferred source required")
    return value


def previous(alias):
    require(alias in PARENTS, "Only M2/M3 are included")
    folder = COHORT / "batch-01-M0-M4/parents" / alias
    row = read(folder / "collection.json")["cells"][0]
    native = read(folder / f"{alias}-incumbent/attempt/native-result.json")
    failure = native["native"]["observer"]["failure"]
    require(
        not row["accepted"]
        and row["disposition"] == "capture_failure"
        and failure["type"] == "CaptureLimit"
        and failure["reason"] == "mandatory_point_event_limit",
        "Preserve valid labels; only the two confirmed capture failures qualify",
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
            f"#SBATCH --job-name=s2-repair-{alias}",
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
        "maximum_native_calls": 2,
        "approval_reference": APPROVAL,
        "python": str(PYTHON),
        "batch": str(output),
        "Slurm_seconds_per_job": 50400,
        "maximum_solver_hours": 24,
        "maximum_reserved_job_hours": 28,
        "automatic_retry": False,
        "wait_for_existing_medium_cohort": True,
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
        and plan["maximum_native_calls"] == 2,
        "Exactly two additional attempts required",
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
    cell = next(c for c in plan["cells"] if c["alias"] == alias)
    release = read(output / "release.json")
    require(
        release == {"plan_sha256": digest(plan), "approval_reference": APPROVAL},
        "Concrete CLI release mismatch",
    )
    binding = {
        "source_commit": source(),
        "mode": "capture_repair",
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
            source(), cell["parent"]["stored_sha256"], APPROVAL, "capture_repair"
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
    path = COHORT / "batch-06-M25-M29/driver-status.json"
    if not path.exists():
        return False
    require(
        read(path)["driver_exit_code"] == 0,
        "Existing controller failed; inspect IDs, do not replay",
    )
    return True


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
        while not baseline_finished():
            wait(30)
        durable_json(
            output / "release.json",
            {"plan_sha256": digest(plan), "approval_reference": APPROVAL},
        )
        queue_command = [
            "squeue",
            "--array",
            "--noheader",
            "--user",
            str(os.getuid()),
            "--format=%i|%T|%j",
        ]
        rows = []
        # Serial execution also avoids competing with the original controller or another repair.
        for alias in PARENTS:
            while True:
                queue = [
                    line.split("|")
                    for line in invoke(queue_command, "queue").splitlines()
                    if line.strip()
                ]
                require(all(len(r) == 3 for r in queue), "Unreadable own queue")
                if len(queue) < 10 and not any(r[2].startswith("s2-") for r in queue):
                    break
                wait(30)
            cell = output / alias
            argv = ["sbatch", "--parsable", str(cell / "job.sbs")]
            durable_json(
                cell / "submission-intent.json",
                {"argv": argv, "maximum_native_calls": 1},
            )
            answer = invoke(argv, "submit-" + alias)
            require(
                re.fullmatch(r"[1-9][0-9]*(?:;ufrn)?", answer),
                "Uncertain submission; never replay",
            )
            job = answer.split(";")[0]
            durable_json(
                cell / "submission.json", {"job_id": job, "raw_response": answer}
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
                    "accounting-" + alias,
                )
                scheduler = academic.accounting(raw, job)
                if scheduler is not None:
                    break
                wait(30)
            if (cell / "result.json").is_file():
                evidence = collect_attempt(cell / "attempt")
                parent = next(c["parent"] for c in plan["cells"] if c["alias"] == alias)
                original_cell = {
                    "name": alias + "-incumbent",
                    "parent": parent,
                    "stage": "incumbent",
                }
                row = academic.cell_report(original_cell, evidence, cell / "attempt")
                root = read(
                    COHORT.parent / "medium-roots-M0-M29-01/medium-progress.json"
                )
                identity = next(
                    r["model_identity"]
                    for r in root["cells"]
                    if r["parent_id"] == row["parent_id"]
                )
                require(
                    row["model_identity"] == identity,
                    "Supplementary label/root mismatch",
                )
            else:
                row = {
                    "cell": alias + "-incumbent",
                    "disposition": "worker_result_unavailable",
                    "native_returns": None,
                }
            row["scheduler"] = scheduler
            row["accepted"] = (
                row["disposition"] == "accepted_label"
                and scheduler["state"] == "COMPLETED"
                and scheduler["exit_code"] == "0:0"
            )
            row["supplementary_attempt"] = True
            row["attempt_directory"] = str(cell / "attempt")
            row["calls_are_within_primary_177"] = False
            rows.append(row)
            durable_json(
                cell / "collection.json", {"source_commit": source(), "cells": [row]}
            )
        report = {
            "source_commit": source(),
            "repair_policy": POLICY,
            "cells": rows,
            "accepted_labels": sum(r["accepted"] for r in rows),
            "planned_additional_calls": 2,
            "calls_are_within_primary_177": False,
            "full_S2_dataset_accepted": False,
        }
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
            error_type=type(error).__name__, message=str(error), never_replay=True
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
        output = BASE / "runs" / ("s2-capture-repair-" + source()[:12]) / "M2-M3-12h-01"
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
            "maximum_new_calls": 2,
            "native_seconds_per_call": 43200,
            "waits_for_existing_medium_cohort": True,
        }
        durable_json(output / "launch.json", receipt)
        print(json.dumps(receipt), flush=True)
    elif args.action == "worker":
        worker(args.output, args.alias)
    else:
        run(args.output)


if __name__ == "__main__":
    main()
