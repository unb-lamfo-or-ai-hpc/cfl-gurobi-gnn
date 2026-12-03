"""Prepared author-owned CLI operator; never run by the agent against HPC."""

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import site
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ACK = "AUTHOR_APPROVES_TWO_TECHNICAL_JOBS_AND_NO_OTHER_GUROBI_SESSIONS"
PROFILES = ("intel-256", "intel-512")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def artifacts(config):
    folder = Path(config["plan_directory"])
    require(sha(folder / "plan.json") == config["plan_sha256"], "Plan changed")
    bundle = Path(config["bundle"])
    require(
        sha(bundle / "bundle-manifest.json") == config["manifest_sha256"],
        "Manifest changed",
    )
    for profile in PROFILES:
        require(
            sha(folder / (profile + ".sbs")) == config["script_sha256"][profile],
            "Script changed",
        )


def preflight(config):
    require(sys.platform == "linux", "Author submission is Linux/Slurm only")
    require(
        re.fullmatch(r"[0-9a-f]{40}", config["operator_source"]) is not None,
        "Exact operator source required",
    )
    require(sha(__file__) == config["operator_sha256"], "Operator source bytes changed")
    require(
        sys.flags.isolated
        == sys.flags.ignore_environment
        == sys.flags.no_user_site
        == 1
        and site.ENABLE_USER_SITE is False,
        "Use isolated Python",
    )
    require("gurobipy" not in sys.modules, "Operator must not import Gurobi")
    require(
        not os.environ.get("SLURM_JOB_ID") and not os.environ.get("SLURM_JOBID"),
        "Run from the service/login CLI",
    )
    artifacts(config)
    bundle = Path(config["bundle"])
    sys.path.insert(0, str(bundle / "src"))
    from cfl_gnn.mvp3.production.planning import load_plan
    from cfl_gnn.mvp3.production.release import verify_bundle

    manifest = verify_bundle(bundle, config["manifest_sha256"])
    plan = load_plan(
        Path(config["plan_directory"]) / "plan.json",
        config["plan_sha256"],
        manifest,
        bundle=bundle,
        manifest_sha256=config["manifest_sha256"],
        execution_root=config["execution_root"],
    )
    require(
        plan["source_commit"] == config["runtime_source"]
        and plan["qualification_id"] == config["qualification_id"],
        "Plan identity changed",
    )
    require(
        sys.executable == plan["python"] and sys.prefix == plan["python_prefix"],
        "Interpreter changed",
    )
    require(
        plan["policy"]["maximum_jobs"] == plan["policy"]["maximum_technical_calls"] == 2
        and plan["policy"]["native_seconds_per_call"] == 10
        and plan["policy"]["job_seconds"] == 300,
        "Budget changed",
    )
    require(
        plan["scientific_release"] is False
        and plan["native_calls_released_by_preparation"] == 0,
        "Preparation reference was altered",
    )
    for profile in PROFILES:
        require(
            not Path(plan["slots"][profile]["output"]).exists(),
            "Preserve an existing compute attempt",
        )
    report = json.loads(Path(config["environment_result"]).read_text())
    semantic = hashlib.sha256(
        json.dumps(
            report, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()
    require(
        semantic == config["environment_content_sha256"], "Returned environment changed"
    )
    require(os.getuid() == report["discovery"]["uid"], "Different operator UID")
    for name, version in report["pins"].items():
        require(
            importlib.metadata.version(name) == version, "Supplement package changed"
        )
        require(
            Path(importlib.metadata.distribution(name).locate_file("")).is_relative_to(
                sys.prefix
            ),
            "Supplement package origin changed",
        )
    for name, item in report["inherited_before"].items():
        require(
            importlib.metadata.version(name) == item["version"]
            and str(importlib.metadata.distribution(name).locate_file(""))
            == item["root"]
            and importlib.util.find_spec(name).origin == item["origin"],
            "Inherited package selection changed",
        )
    require("gurobipy" not in sys.modules, "Unexpected SDK import")
    return plan


def command(argv, folder, label, environment):
    stdout = folder / (label + ".stdout.log")
    stderr = folder / (label + ".stderr.log")
    with stdout.open("xb") as out, stderr.open("xb") as err:
        result = subprocess.run(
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
        stdout.stat().st_size + stderr.stat().st_size <= 1024**2,
        "Observed client log limit exceeded",
    )
    require(result.returncode == 0, "Client command failed: " + label)
    return stdout.read_text(encoding="utf-8").strip()


def submit(config, acknowledgement, release_reference, *, check=preflight, run=command):
    require(
        acknowledgement == ACK,
        "Explicit author release and no-other-Gurobi attestation required",
    )
    require(
        release_reference and release_reference != "PENDING_AUTHOR_CLI_RELEASE",
        "Specific author release reference required",
    )
    plan = check(config)
    folder = Path(config["plan_directory"])
    operator = folder / "author-cli-20261130-01"
    operator.mkdir(mode=0o700, exist_ok=False)
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("SBATCH_", "SRUN_"))
        and key not in ("SLURM_EXPORT_ENV", "SLURM_CLUSTERS")
    }
    journal = {
        "runtime_source": config["runtime_source"],
        "operator_source": config.get("operator_source", "offline-test-fixture"),
        "qualification_id": config["qualification_id"],
        "plan_sha256": config["plan_sha256"],
        "script_sha256": config["script_sha256"],
        "operator_script_sha256": sha(__file__),
        "author_release_reference": release_reference,
        "author_attests_no_other_Gurobi_until_both_jobs_terminal": True,
        "attestation_scope": "author_report_not_globally_machine_observed",
        "attested_sessions_scope": "researcher_project_license_sessions_not_other_users_clusterwide",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "maximum_native_calls_authorized": 2,
        "maximum_submissions_authorized": 2,
        "native_seconds_per_call": 10,
        "Slurm_seconds_per_job": 300,
        "scientific_release": False,
        "automatic_retry": False,
        "plan_preparation_reference_preserved": plan["approval_reference"],
    }
    write_new(operator / "author-release.json", journal)
    jobs, attempted, tests = {}, [], []
    phase = "closed-own-jobs-check"
    try:
        queue = run(
            ["squeue", "--noheader", "--user", config["user"], "--format=%i|%T|%j"],
            operator,
            "own-jobs-before",
            environment,
        )
        require(not queue.strip(), "Other own jobs are active; stop without submission")
        for profile in PROFILES:
            phase = "test-only-" + profile
            artifacts(config)
            write_new(
                operator / (phase + ".intent.json"),
                {
                    "argv": ["sbatch", "--test-only", str(folder / (profile + ".sbs"))],
                    "jobs_submitted": 0,
                },
            )
            run(
                ["sbatch", "--test-only", str(folder / (profile + ".sbs"))],
                operator,
                phase,
                environment,
            )
            tests.append(profile)
        phase = "claim-single-submission-release"
        write_new(folder / "operator-submission-intent.json", journal)
        for profile in PROFILES:
            phase = "submit-" + profile
            artifacts(config)
            write_new(
                operator / (phase + ".intent.json"),
                {
                    "profile": profile,
                    "argv": ["sbatch", "--parsable", str(folder / (profile + ".sbs"))],
                    "maximum_calls_for_this_slot": 1,
                },
            )
            attempted.append(profile)
            response = run(
                ["sbatch", "--parsable", str(folder / (profile + ".sbs"))],
                operator,
                phase,
                environment,
            )
            match = re.fullmatch(r"([1-9][0-9]*)(?:;([A-Za-z0-9_-]+))?", response)
            require(
                match is not None
                and (match.group(2) is None or match.group(2) == config["cluster"]),
                "Ambiguous submission response; never resubmit",
            )
            job = match.group(1)
            require(
                job not in jobs.values(), "Duplicate job response; preserve all intents"
            )
            jobs[profile] = job
            write_new(
                operator / (phase + ".response.json"),
                {"profile": profile, "job_id": job, "raw_response": response},
            )
        result = {
            **journal,
            "stage": "two_submissions_recorded_pending_terminal_reconciliation",
            "job_ids": jobs,
            "submission_requests_attempted": attempted,
            "successful_test_only_profiles": tests,
            "native_optimization_calls_observed": None,
            "native_call_count_scope": "unknown_until_worker_receipts_are_collected",
            "further_submissions_authorized": False,
        }
        write_new(operator / "submission-result.json", result)
        return operator / "submission-result.json"
    except Exception as error:
        write_new(
            operator / "submission-failure.json",
            {
                **journal,
                "failed_phase": phase,
                "exception_type": type(error).__name__,
                "message": str(error),
                "confirmed_job_ids": jobs,
                "submission_requests_attempted": attempted,
                "successful_test_only_profiles": tests,
                "native_optimization_calls_observed": None if attempted else 0,
                "submission_outcome_may_be_unknown": len(attempted) > len(jobs),
                "do_not_retry_or_resubmit": True,
            },
        )
        raise


def main():
    config = json.loads(sys.argv[1])
    if os.name == "posix":
        os.umask(0o077)
    result = submit(config, sys.argv[2], sys.argv[3])
    print(
        json.dumps(
            {
                "return_file": str(result),
                "maximum_native_calls_authorized": 2,
                "scientific_release": False,
            }
        )
    )


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
