"""Author CLI: six batches of five original medium incumbent-label jobs.

Commands may be entered together. Detached controllers wait for their predecessor
batch to finish, keeping five CFL jobs queued and one CFL session at a time.
Scientific workers remain the installed faa99d4 source. Completed roots are reused.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path("/home/vrrcelestino/cfl-gurobi-gnn-mvp30")
RUN = BASE / "runs/s2-academic-faa99d433e70"
COHORT = RUN / "medium-labels-M0-M29-01"
ROOT_COHORT = RUN / "medium-roots-M0-M29-01"
PYTHON = BASE / "runs/66f6137379c6/environment-b99fa40b5b21-01/venv/bin/python"
SOURCE = "faa99d433e70b03b00c961345a6f07ca81f60686"
LICENSE = "/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic"
APPROVAL = "author-medium-labels-six-batches-five-jobs-one-session-20261201"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def aliases(number):
    check(type(number) is int and 1 <= number <= 6, "Select batch1 through batch6")
    return [f"M{i}" for i in range(5 * (number - 1), 5 * number)]


def folder(number):
    names = aliases(number)
    return COHORT / f"batch-{number:02d}-{names[0]}-{names[-1]}"


def previous_finished(number):
    if number == 1:
        return True
    path = folder(number - 1) / "driver-status.json"
    if not path.exists():
        return False
    check(
        read(path)["driver_exit_code"] == 0,
        "Previous controller failed; retain IDs, never replay",
    )
    return True


def slots(raw, known=()):
    rows = [line.split("|") for line in raw.splitlines() if line.strip()]
    check(
        all(len(r) == 3 and re.fullmatch(r"[0-9]+(?:[_+][0-9]+)?", r[0]) for r in rows),
        "Unreadable own queue",
    )
    own = {r[0] for r in rows} | set(known)
    cfl = {r[0] for r in rows if r[2].startswith("s2-")} | set(known)
    return max(0, min(5 - len(cfl), 10 - len(own)))


def queue_argv():
    return [
        "squeue",
        "--array",
        "--noheader",
        "--user",
        str(os.getuid()),
        "--format=%i|%T|%j",
    ]


def submit_argv(script, tail):
    argv = ["sbatch", "--parsable"]
    if tail:
        check(re.fullmatch(r"[1-9][0-9]*", tail), "Invalid predecessor ID")
        argv.append("--dependency=afterany:" + tail)
    return argv + [str(script)]


def retryable(batch, cell):
    path = batch / cell / "attempt/worker-error.json"
    return path.exists() and read(path).get("exception_type") == "GurobiError"


def root_rows():
    report = read(ROOT_COHORT / "medium-progress.json")
    rows = {row["parent_id"]: row for row in report["cells"]}
    check(
        report["source_commit"] == SOURCE
        and report["stage"] == "root_relaxation"
        and report["status"] == "cohort_finished"
        and report["accepted_roots"] == 30
        and len(report["cells"]) == len(rows) == 30
        and set(rows) == {f"CFL_medium_instance_{i}" for i in range(30)}
        and all(row["accepted"] for row in rows.values()),
        "Expected thirty accepted original medium roots",
    )
    return rows


def roots_finished():
    status = ROOT_COHORT / "batch-06-M25-M29/driver-status.json"
    if not status.exists():
        return False
    check(
        read(status)["driver_exit_code"] == 0,
        "Root controller failed; preserve its jobs",
    )
    root_rows()
    return True


def publish(*, finished=False):
    roots = root_rows()
    paths = sorted(COHORT.glob("batch-*/parents/*/collection.json"))
    paths += sorted(COHORT.glob("retry-batch-*/parents/*/collection.json"))
    attempts, chosen = [], {}
    for path in paths:
        report = read(path)
        check(
            report["source_commit"] == SOURCE and len(report["cells"]) == 1,
            "Wrong medium collection",
        )
        row = {
            **report["cells"][0],
            "collection_file": str(path),
            "retry": path.parent.parent.parent.name.startswith("retry-"),
        }
        check(
            row["stage"] == "incumbent"
            and row["parent_id"] in {f"CFL_medium_instance_{i}" for i in range(30)},
            "Unexpected scientific cell",
        )
        if row["accepted"]:
            check(
                row["model_identity"] == roots[row["parent_id"]]["model_identity"],
                "Medium root/label model mismatch",
            )
        attempts.append(row)
        key = row["parent_id"]
        if key not in chosen or not chosen[key]["accepted"]:
            chosen[key] = row
    accepted = sum(r["accepted"] for r in chosen.values())
    report = {
        "schema_version": "mvp3-s2-medium-labels-progress-v1",
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": SOURCE,
        "stage": "incumbent",
        "planned_labels": 30,
        "accepted_labels": accepted,
        "processed_primary_cells": sum(not r["retry"] for r in attempts),
        "retry_attempts_collected": sum(r["retry"] for r in attempts),
        "native_returns_reported": sum(r.get("native_returns", 0) for r in attempts),
        "native_return_count_complete": all("native_returns" in r for r in attempts),
        "status": (
            "cohort_finished" if accepted == 30 else "finished_with_unavailable_labels"
        )
        if finished
        else "collecting",
        "problems": [
            r["cell"] + ":" + r["disposition"]
            for r in chosen.values()
            if not r["accepted"]
        ],
        "CFL_queued_limit": 5,
        "shared_queued_limit": 10,
        "CFL_session_limit": 1,
        "global_session_allocation": "one per project",
        "full_S2_dataset_accepted": False,
        "labels_started": True,
        "cells": list(chosen.values()),
        "attempts": attempts,
    }
    temporary = COHORT / "medium-labels-progress.next.json"
    write(temporary, report)
    temporary.replace(COHORT / "medium-labels-progress.json")
    print(
        json.dumps({k: v for k, v in report.items() if k not in ("cells", "attempts")}),
        flush=True,
    )
    return report


def execute(academic, output, names, *, retry=False, wait=time.sleep):
    """Five one-call jobs, chained independently of controller connectivity."""
    check(0 < len(names) <= 5 and len(names) == len(set(names)), "Invalid job group")
    check(set(names) <= {f"M{i}" for i in range(30)}, "Only original medium parents")
    output.mkdir(parents=True, exist_ok=True)
    environment = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("SBATCH_", "SRUN_"))
        and k not in ("SLURM_CLUSTERS", "SLURM_EXPORT_ENV")
    }
    environment["GRB_LICENSE_FILE"] = LICENSE
    ordinal = 0

    def invoke(argv, label):
        return academic.client(argv, output, label, environment)

    # No partial group is released alongside another CFL controller.
    while True:
        ordinal += 1
        if slots(invoke(queue_argv(), f"admission-{ordinal}")) >= 5:
            break
        wait(30)
    active, tail = {}, None
    for alias in names:
        batch = output / "parents" / alias
        plan = academic.prepare(
            batch,
            [alias],
            "incumbent",
            SOURCE,
            python=str(PYTHON),
            data_root="/home/Projeto_LAMFO_LAPPS/data/CFL",
            account="sxdsouza",
            qos="preempt",
        )
        cell = plan["cells"][0]["name"]
        write(
            batch / "release.json",
            {
                "acknowledgement": academic.ACK,
                "approval_reference": APPROVAL + f"-{alias}-retry{int(retry)}",
                "source_commit": SOURCE,
                "plan_sha256": academic.digest(plan),
                "maximum_native_calls": 1,
            },
        )
        while True:
            ordinal += 1
            if slots(invoke(queue_argv(), f"queue-{ordinal}"), active) >= 1:
                break
            wait(30)
        argv = submit_argv(plan["cells"][0]["script"], tail)
        write(
            batch / cell / "submission-intent.json",
            {
                "argv": argv,
                "source_commit": SOURCE,
                "maximum_native_calls": 1,
                "retry": retry,
            },
        )
        response = invoke(argv, "submit-" + alias)
        check(
            re.fullmatch(r"[1-9][0-9]*(?:;ufrn)?", response),
            "Unknown submission outcome; retain intent and never replay",
        )
        job = response.split(";")[0]
        check(job not in active, "Duplicate job ID")
        write(
            batch / cell / "submission.json", {"job_id": job, "raw_response": response}
        )
        active[job] = (alias, batch, cell)
        tail = job
    write(output / "submissions.json", {job: item[0] for job, item in active.items()})
    print(
        json.dumps(
            {
                "batch": str(output),
                "submitted_jobs": len(active),
                "job_ids": list(active),
            }
        ),
        flush=True,
    )
    rows = []
    while active:
        ordinal += 1
        for job, (alias, batch, cell) in list(active.items()):
            raw = invoke(
                [
                    "sacct",
                    "--noheader",
                    "--parsable2",
                    "--jobs",
                    job,
                    "--format=JobIDRaw,State%40,ExitCode,ElapsedRaw,AllocTRES%200,NodeList%100,MaxRSS",
                ],
                f"accounting-{job}-{ordinal}",
            )
            observed = academic.accounting(raw, job)
            if observed is None:
                continue
            try:
                report = academic.collect(batch, {cell: observed})
            except Exception as error:
                report = {
                    "source_commit": SOURCE,
                    "cells": [
                        {
                            "cell": cell,
                            "parent_id": f"CFL_medium_instance_{alias[1:]}",
                            "stage": "incumbent",
                            "accepted": False,
                            "disposition": "collection_error",
                            "scheduler": observed,
                            "error_type": type(error).__name__,
                        }
                    ],
                }
            write(batch / "collection.json", report)
            rows.extend(report["cells"])
            del active[job]
            publish()
        if active:
            wait(30)
    write(
        output / "collection.json",
        {
            "source_commit": SOURCE,
            "cells": rows,
            "planned": len(names),
            "accepted": sum(row["accepted"] for row in rows),
            "retry": retry,
        },
    )
    return rows


def retry_names():
    result = []
    for path in sorted(COHORT.glob("batch-*/parents/*/collection.json")):
        row = read(path)["cells"][0]
        if not row["accepted"] and retryable(path.parent, row["cell"]):
            result.append(row["cell"].split("-")[0])
    return result


def work(academic, number, *, wait=time.sleep):
    output = folder(number)
    if number > 1:
        print(
            json.dumps({"status": "waiting_for_previous_batch", "batch": number}),
            flush=True,
        )
    while not previous_finished(number):
        wait(30)
    academic.source_identity(SOURCE)
    if number == 1:
        print(json.dumps({"status": "waiting_for_medium_roots"}), flush=True)
        while not roots_finished():
            wait(30)
    execute(academic, output, aliases(number), wait=wait)
    if number == 6:
        # Extra attempts follow all30 primaries and never block the next primary batch.
        retry = retry_names()
        for start in range(0, len(retry), 5):
            execute(
                academic,
                COHORT / f"retry-batch-{start // 5 + 1:02d}",
                retry[start : start + 5],
                retry=True,
                wait=wait,
            )
        return publish(finished=True)
    return publish()


def launch(number):
    check(
        sys.flags.isolated == 1 and Path(sys.executable) == PYTHON,
        "Use the reviewed isolated Python",
    )
    names = aliases(number)
    COHORT.mkdir(parents=True, exist_ok=True, mode=0o700)
    raw = Path(__file__).read_bytes()
    policy = {
        "operator_sha256": hashlib.sha256(raw).hexdigest(),
        "scientific_source": SOURCE,
        "stage": "incumbent",
        "parents": [f"M{i}" for i in range(30)],
        "distinct_primary_jobs": 30,
        "jobs_per_command": 5,
        "CFL_queued_limit": 5,
        "shared_queued_limit": 10,
        "CFL_session_limit": 1,
        "Agrologistic_session_limit": 1,
        "maximum_Gurobi_error_retries_per_parent": 1,
        "approval_reference": APPROVAL,
    }
    policy_path = COHORT / "policy.json"
    if policy_path.exists():
        check(
            read(policy_path) == policy, "Different medium operator already initialized"
        )
    else:
        write(policy_path, policy)
    output = folder(number)
    output.mkdir(exist_ok=False, mode=0o700)
    script = output / "command.py"
    with script.open("xb") as stream:
        stream.write(raw)
    with (
        (output / "driver.stdout.log").open("xb") as out,
        (output / "driver.stderr.log").open("xb") as err,
    ):
        child = subprocess.Popen(
            [str(PYTHON), "-I", "-B", str(script), "--batch", str(number), "--worker"],
            cwd=output,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
    receipt = {
        "batch": number,
        "parents": names,
        "controller_pid": child.pid,
        "planned_primary_jobs": 5,
        "status_file": str(output / "driver-status.json"),
        "log_directory": str(output),
        "progress_file": str(COHORT / "medium-labels-progress.json"),
    }
    write(output / "controller.json", receipt)
    print(json.dumps(receipt))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, choices=range(1, 7), required=True)
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    if not args.worker:
        launch(args.batch)
        return
    check(
        sys.flags.isolated == 1 and Path(sys.executable) == PYTHON,
        "Use isolated Python",
    )
    status = {"driver_exit_code": 1, "batch": args.batch}
    try:
        sys.path.insert(0, str(RUN / "source/src"))
        from cfl_gnn.mvp3 import academic

        result = work(academic, args.batch)
        status.update(
            driver_exit_code=0, accepted_medium_labels=result["accepted_labels"]
        )
    except Exception as error:
        status.update(
            error_type=type(error).__name__,
            message=str(error),
            never_replay_uncertain_submissions=True,
        )
        raise
    finally:
        write(folder(args.batch) / "driver-status.json", status)


if __name__ == "__main__":
    main()
