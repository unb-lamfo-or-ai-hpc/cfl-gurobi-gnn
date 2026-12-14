"""Author CLI: finish the easy cohort with five queued jobs and one CFL session.

The unchanged faa99d4 workers perform the science. afterany dependencies serialize
this project's jobs and allow later cells to proceed after a failed predecessor.
Agrologistic must use at most one session under the author's shared allocation.
"""

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

BASE = Path("/home/vrrcelestino/cfl-gurobi-gnn-mvp30")
RUN = BASE / "runs/s2-academic-faa99d433e70"
CAMPAIGN = RUN / "easy-E2-E29-01"
OUTPUT = CAMPAIGN / "queue5-serial-20261201"
PYTHON = BASE / "runs/66f6137379c6/environment-b99fa40b5b21-01/venv/bin/python"
SOURCE = "faa99d433e70b03b00c961345a6f07ca81f60686"
APPROVAL = "author-manual-five-queued-one-session-per-project-20261201"
LICENSE = "/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def check(condition, message):
    if not condition:
        raise ValueError(message)


def process(pid):
    """Read a local service process; never address a compute-node worker."""
    path = Path("/proc") / str(pid)
    try:
        args = (path / "cmdline").read_bytes().decode().strip("\0").split("\0")
        state = (path / "stat").read_text().rsplit(")", 1)[1].split()[0]
        check(path.stat().st_uid == os.getuid(), "Unexpected controller owner")
        return args, state
    except FileNotFoundError:
        return [], "gone"


def incomplete_batches():
    return [
        batch
        for batch in CAMPAIGN.glob("incumbent-E*")
        if batch.is_dir() and not (batch / "collection.json").exists()
    ]


def children(pid):
    return (Path(f"/proc/{pid}/task/{pid}/children")).read_text().split()


def quiesce_previous():
    """Pause only the shell; let its current scientific pair finish naturally."""
    pid = int((CAMPAIGN / "controller.pid").read_text())
    expected = [str(CAMPAIGN / "command.sh"), "--worker"]
    frozen = False
    try:
        for _ in range(120):
            args, state = process(pid)
            if state in ("gone", "Z"):
                check(not incomplete_batches(), "Old batch incomplete; preserve IDs")
                return
            check(
                args[-2:] == expected and Path(args[0]).name == "bash",
                "Wrong old controller",
            )
            os.kill(pid, signal.SIGSTOP)
            frozen = True
            for _ in range(50):
                if process(pid)[1] == "T":
                    break
                time.sleep(0.1)
            check(process(pid)[1] == "T", "Could not pause old shell")
            child_ids = children(pid)
            check(len(child_ids) <= 1, "Unexpected old shell children")
            child = int(child_ids[0]) if child_ids else None
            child_args = process(child)[0] if child else []
            entry = str(RUN / "source/scripts/mvp3/collect_s2.py")
            is_run = len(child_args) >= 6 and child_args[:5] == [
                str(PYTHON),
                "-I",
                "-B",
                entry,
                "run",
            ]
            if is_run:
                batch = Path(child_args[5])
                check(
                    batch.parent == CAMPAIGN and batch.name.startswith("incumbent-E"),
                    "Unexpected old batch",
                )
                print(
                    json.dumps(
                        {"status": "waiting_for_current_pair", "batch": str(batch)}
                    ),
                    flush=True,
                )
                deadline = time.monotonic() + 172800
                while process(child)[1] not in ("gone", "Z"):
                    check(
                        time.monotonic() < deadline, "Current pair monitoring expired"
                    )
                    time.sleep(5)
                check(
                    (batch / "collection.json").exists(),
                    "Old pair has no collection; retain IDs",
                )
            elif child or incomplete_batches():
                # A prepare/progress subprocess may be between stages. Do not kill it.
                os.kill(pid, signal.SIGCONT)
                frozen = False
                time.sleep(1)
                continue
            check(not incomplete_batches(), "Uncollected old submission; do not repeat")
            os.kill(pid, signal.SIGTERM)
            os.kill(pid, signal.SIGCONT)
            frozen = False
            for _ in range(100):
                if process(pid)[1] in ("gone", "Z"):
                    write(
                        OUTPUT / "handover.json",
                        {
                            "old_controller_pid": pid,
                            "old_pair_finished": True,
                            "only_service_shell_retired": True,
                            "jobs_cancelled": 0,
                        },
                    )
                    return
                time.sleep(0.1)
            raise ValueError("Old shell has not exited; no new submissions")
        raise ValueError("No stable pair boundary; old controller left running")
    finally:
        if frozen and process(pid)[1] == "T":
            os.kill(pid, signal.SIGCONT)


def queue_rows(raw):
    rows = [line.split("|") for line in raw.splitlines() if line.strip()]
    check(
        all(len(r) == 3 and re.fullmatch(r"[0-9]+(?:[_+][0-9]+)?", r[0]) for r in rows),
        "Unreadable queue",
    )
    return rows


def available_slots(raw, known):
    rows = queue_rows(raw)
    own = {r[0] for r in rows} | set(known)
    cfl = {r[0] for r in rows if r[2].startswith("s2-")} | set(known)
    return max(0, min(5 - len(cfl), 10 - len(own)))


def submit_argv(script, predecessor):
    args = ["sbatch", "--parsable"]
    if predecessor:
        check(re.fullmatch(r"[1-9][0-9]*", predecessor), "Invalid predecessor")
        args.append("--dependency=afterany:" + predecessor)
    return args + [str(script)]


def retryable(batch, cell):
    error = Path(batch) / cell / "attempt/worker-error.json"
    return error.is_file() and read(error).get("exception_type") == "GurobiError"


def baseline():
    paths = [
        RUN / "root-E0-E1-01/collection.json",
        RUN / "labels-E0-E1-01/collection.json",
    ]
    paths += sorted(CAMPAIGN.glob("*/collection.json"))
    rows = []
    for path in paths:
        report = read(path)
        check(report["source_commit"] == SOURCE, "Wrong retained source")
        for original in report["cells"]:
            rows.append({**original, "collection_file": str(path)})
    keys = [(r["parent_id"], r["stage"]) for r in rows]
    check(len(keys) == len(set(keys)), "Duplicate retained cell")
    check(
        sum(r["accepted"] and r["stage"] == "root_relaxation" for r in rows) == 30,
        "Expected thirty retained roots",
    )
    return rows


def progress(retained, attempts, finished=False):
    selected = {(r["parent_id"], r["stage"]): r for r in retained}
    for row in attempts:
        key = row["parent_id"], row["stage"]
        if key not in selected or not selected[key]["accepted"]:
            selected[key] = row
    rows = list(selected.values())
    for row in rows:
        if row["stage"] == "incumbent" and row["accepted"]:
            root = selected[(row["parent_id"], "root_relaxation")]
            check(
                row["model_identity"] == root["model_identity"],
                "Root/label model mismatch",
            )
    labels = sum(r["stage"] == "incumbent" and r["accepted"] for r in rows)
    failures = [r["cell"] + ":" + r["disposition"] for r in rows if not r["accepted"]]
    total_attempts = retained + attempts
    report = {
        "schema_version": "mvp3-s2-easy-cohort-progress-v2",
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": SOURCE,
        "status": ("cohort_finished" if labels == 30 else "finished_with_failures")
        if finished
        else "collecting",
        "maximum_new_primary_calls": 56,
        "new_planned_cells_processed": len(rows) - 4,
        "accepted_easy_roots": 30,
        "planned_easy_roots": 30,
        "accepted_easy_labels": labels,
        "planned_easy_labels": 30,
        "native_returns_reported": sum(
            r.get("native_returns", 0) for r in total_attempts
        ),
        "native_return_count_complete": all(
            "native_returns" in r for r in total_attempts
        ),
        "easy_cohort_all_points_accepted": labels == 30,
        "full_S2_dataset_accepted": False,
        "problems": failures,
        "queue_limit": 5,
        "CFL_session_limit": 1,
        "global_session_allocation": "one per project",
        "maximum_retries_per_Gurobi_error": 1,
        "attempts": attempts,
        "cells": rows,
        "retry_attempts_collected": sum(r["retry_ordinal"] > 0 for r in attempts),
        "retry_accounting": "Additional attempts; never additional distinct primary cells or silent replacements",
    }
    temporary = OUTPUT / "progress.next.json"
    write(temporary, report)
    temporary.replace(CAMPAIGN / "easy-progress.json")
    print(
        json.dumps({k: v for k, v in report.items() if k not in ("cells", "attempts")}),
        flush=True,
    )
    return report


def dispatch(academic, retained, *, wait=time.sleep):
    """Only new unsubmitted cells. Failed primary calls remain visible after retry."""
    done = {r["cell"] for r in retained if r["stage"] == "incumbent"}
    pending = deque((f"E{i}", 0) for i in range(2, 30) if f"E{i}-incumbent" not in done)
    active, attempts, tail, ordinal = {}, [], None, 0
    environment = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("SBATCH_", "SRUN_"))
        and k not in ("SLURM_CLUSTERS", "SLURM_EXPORT_ENV")
    }
    environment["GRB_LICENSE_FILE"] = LICENSE
    for row in retained:
        if (
            row["stage"] == "incumbent"
            and not row["accepted"]
            and retryable(Path(row["collection_file"]).parent, row["cell"])
        ):
            pending.append((row["cell"].split("-")[0], 1))

    def invoke(argv, label):
        return academic.client(argv, OUTPUT, label, environment)

    initial = queue_rows(
        invoke(
            [
                "squeue",
                "--array",
                "--noheader",
                "--user",
                str(os.getuid()),
                "--format=%i|%T|%j",
            ],
            "initial-queue",
        )
    )
    check(
        not any(r[2].startswith("s2-") for r in initial),
        "Other CFL jobs remain active; no competing controller",
    )
    progress(retained, attempts)
    while pending or active:
        ordinal += 1
        for job, item in list(active.items()):
            alias, retry, batch, cell = item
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
                # A corrupt or invalid scientific result is recorded, never accepted.
                report = {
                    "source_commit": SOURCE,
                    "cells": [
                        {
                            "cell": cell,
                            "parent_id": f"CFL_easy_instance_{alias[1:]}",
                            "stage": "incumbent",
                            "accepted": False,
                            "disposition": "collection_error",
                            "scheduler": observed,
                            "error_type": type(error).__name__,
                        }
                    ],
                }
            write(batch / "collection.json", report)
            row = {
                **report["cells"][0],
                "collection_file": str(batch / "collection.json"),
                "retry_ordinal": retry,
            }
            attempts.append(row)
            if retry == 0 and not row["accepted"] and retryable(batch, cell):
                pending.append((alias, 1))
            del active[job]
            progress(retained, attempts)
        raw = invoke(
            [
                "squeue",
                "--array",
                "--noheader",
                "--user",
                str(os.getuid()),
                "--format=%i|%T|%j",
            ],
            f"queue-{ordinal}",
        )
        slots = available_slots(raw, active)
        for _ in range(min(slots, len(pending))):
            alias, retry = pending.popleft()
            batch = OUTPUT / "attempts" / f"{alias}-try{retry}"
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
                    "approval_reference": APPROVAL + f"-{alias}-try{retry}",
                    "source_commit": SOURCE,
                    "plan_sha256": academic.digest(plan),
                    "maximum_native_calls": 1,
                },
            )
            argv = submit_argv(plan["cells"][0]["script"], tail)
            write(
                batch / cell / "submission-intent.json",
                {
                    "argv": argv,
                    "source_commit": SOURCE,
                    "maximum_native_calls": 1,
                    "retry_ordinal": retry,
                },
            )
            response = invoke(argv, f"submit-{alias}-try{retry}")
            check(
                re.fullmatch(r"[1-9][0-9]*(?:;ufrn)?", response),
                "Ambiguous submission; retain intent, never replay",
            )
            job = response.split(";")[0]
            check(job not in active, "Duplicate returned job ID")
            write(
                batch / cell / "submission.json",
                {"job_id": job, "raw_response": response},
            )
            active[job] = (alias, retry, batch, cell)
            tail = job
        if pending or active:
            wait(30)
    return progress(retained, attempts, finished=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    check(
        sys.flags.isolated == 1 and Path(sys.executable) == PYTHON,
        "Use the reviewed isolated Python",
    )
    if not args.worker:
        check(CAMPAIGN.is_dir(), "Original campaign missing")
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        script = OUTPUT / "command.py"
        raw = Path(__file__).read_bytes()
        with script.open("xb") as stream:
            stream.write(raw)
        if (CAMPAIGN / "easy-progress.json").exists():
            with (OUTPUT / "easy-progress.before.json").open("xb") as stream:
                stream.write((CAMPAIGN / "easy-progress.json").read_bytes())
        write(
            OUTPUT / "policy.json",
            {
                "operator_sha256": hashlib.sha256(raw).hexdigest(),
                "scientific_worker_source": SOURCE,
                "CFL_queued_limit": 5,
                "shared_queued_limit": 10,
                "CFL_session_limit": 1,
                "Agrologistic_session_limit": 1,
                "Gurobi_error_retries": 1,
                "approval_reference": APPROVAL,
                "primary_scope": "remaining original E2-E29 labels only",
            },
        )
        with (
            (OUTPUT / "driver.stdout.log").open("xb") as out,
            (OUTPUT / "driver.stderr.log").open("xb") as err,
        ):
            child = subprocess.Popen(
                [str(PYTHON), "-I", "-B", str(script), "--worker"],
                cwd=OUTPUT,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                start_new_session=True,
            )
        write(OUTPUT / "controller.json", {"pid": child.pid})
        print(
            json.dumps(
                {
                    "controller_pid": child.pid,
                    "status": "handover_started",
                    "progress_file": str(CAMPAIGN / "easy-progress.json"),
                    "logs": str(OUTPUT),
                    "status_file": str(OUTPUT / "driver-status.json"),
                }
            )
        )
        return
    status = {"driver_exit_code": 1}
    try:
        quiesce_previous()
        sys.path.insert(0, str(RUN / "source/src"))
        from cfl_gnn.mvp3 import academic

        academic.source_identity(SOURCE)
        final = dispatch(academic, baseline())
        status = {
            "driver_exit_code": 0,
            "accepted_easy_labels": final["accepted_easy_labels"],
            "all_easy_points_accepted": final["easy_cohort_all_points_accepted"],
        }
    except Exception as error:
        status["error_type"] = type(error).__name__
        status["message"] = str(error)
        status["never_replay_uncertain_submissions"] = True
        raise
    finally:
        write(OUTPUT / "driver-status.json", status)


if __name__ == "__main__":
    main()
