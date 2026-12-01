"""Scientific S2 path with invented models and scheduler doubles; no real SDK."""

# ruff: noqa: E402 -- source-only test bootstrap
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from fake_native import fake_api
from fixtures import bundle

from cfl_gnn.mvp3 import academic
from cfl_gnn.mvp3.collection import collect_attempt
from cfl_gnn.mvp3.contract import ContractError, digest, load_json
from cfl_gnn.mvp3.journal import durable_json, file_sha256


class AcademicS2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.data = self.root / "inputs"
        self.data.mkdir()
        self.batch = self.root / "runs" / "s2-first"
        self.bundle = copy.deepcopy(bundle())
        self.parents = self.bundle["catalogue"]["parents"][:2]
        for parent in self.parents:
            path = self.data / (parent["original_id"] + ".lp.gz")
            path.write_bytes(b"invented input; fake SDK only")
            parent["stored_bytes"] = path.stat().st_size
            parent["stored_sha256"] = file_sha256(path)
        self.scope = ExitStack()
        self.addCleanup(self.scope.close)
        self.scope.enter_context(patch.object(academic, "EXECUTION_ROOT", self.root))
        self.scope.enter_context(
            patch.object(academic, "load_bundle", return_value=self.bundle)
        )
        self.scope.enter_context(
            patch("cfl_gnn.mvp3.native.load_bundle", return_value=self.bundle)
        )
        self.scope.enter_context(patch.object(academic, "source_identity"))
        self.scope.enter_context(patch.object(academic, "worker_runtime"))
        self.scope.enter_context(
            patch.object(academic.os, "getuid", return_value=1271, create=True)
        )
        self.scope.enter_context(patch.dict(os.environ, {"SLURM_JOB_ID": "101"}))
        self.scope.enter_context(
            patch.object(
                academic.importlib.metadata, "version", return_value="test-only"
            )
        )

    def prepare(self, stage="root_relaxation", aliases=None):
        return academic.prepare(
            self.batch,
            aliases or ["E0", "E1"],
            stage,
            "a" * 40,
            python=sys.executable,
            data_root=self.data,
            account="test-account",
            qos="test-qos",
        )

    def release(self, plan):
        durable_json(
            self.batch / "release.json",
            {
                "source_commit": plan["source_commit"],
                "plan_sha256": digest(plan),
                "acknowledgement": academic.ACK,
                "approval_reference": "invented-test-release",
            },
        )

    def observed(self, state="COMPLETED", exit_code="0:0"):
        return {
            cell["name"]: {"job_id": "101", "state": state, "exit_code": exit_code}
            for cell in self.plan["cells"]
        }

    def test_real_primary_root_profile_and_interrupted_capture_are_accepted(self):
        self.plan = self.prepare()
        self.release(self.plan)
        api, model, env = fake_api()
        result = academic.worker(self.batch, self.plan["cells"][0]["name"], api=api)
        self.assertEqual(result["disposition"], "accepted_feature")
        self.assertEqual(result["native_status"], 11)
        self.assertEqual(model.calls, 1)
        self.assertEqual(model.parameters["TimeLimit"], 28800)
        self.assertEqual(model.parameters["Threads"], 0)
        self.assertEqual(result["root_point"]["root_vector"]["count"], 20)
        self.assertEqual(result["root_point"]["root_event"]["cut_pass"], 0)
        self.assertEqual(model.ModelSense, 1)
        self.assertTrue(env.closed)
        report = academic.collect(self.batch, self.observed())
        self.assertEqual(report["accepted"], 1)
        self.assertFalse(report["full_S2_dataset_accepted"])
        self.assertEqual(report["cells"][1]["disposition"], "missing_or_worker_failure")

    def test_audited_final_incumbent_is_the_label(self):
        self.plan = self.prepare("incumbent")
        self.release(self.plan)
        api, model, _ = fake_api()
        result = academic.worker(self.batch, self.plan["cells"][0]["name"], api=api)
        self.assertEqual(result["disposition"], "accepted_label")
        self.assertEqual(result["final_point"]["count"], 20)
        self.assertEqual(model.calls, 1)
        self.assertIsNone(result["root_point"])
        self.assertEqual(academic.collect(self.batch, self.observed())["accepted"], 1)

    def test_feasible_above_gap_is_not_an_accepted_training_label(self):
        self.plan = self.prepare("incumbent")
        self.release(self.plan)
        api, model, _ = fake_api()
        original = model.optimize

        def time_limit(callback):
            original(callback)
            model.Status, model.MIPGap = 9, 0.02

        model.optimize = time_limit
        result = academic.worker(self.batch, self.plan["cells"][0]["name"], api=api)
        self.assertEqual(result["disposition"], "audited_incumbent_above_label_gap")
        self.assertEqual(result["final_audit"]["status"], "qualified")
        self.assertEqual(academic.collect(self.batch, self.observed())["accepted"], 0)

    def test_terminal_failure_or_missing_accounting_never_qualifies_a_point(self):
        self.plan = self.prepare()
        self.release(self.plan)
        api, _, _ = fake_api()
        academic.worker(self.batch, self.plan["cells"][0]["name"], api=api)
        self.assertEqual(academic.collect(self.batch)["accepted"], 0)
        self.assertEqual(
            academic.collect(self.batch, self.observed("TIMEOUT", "0:0"))["accepted"], 0
        )
        self.assertEqual(
            academic.collect(self.batch, self.observed("COMPLETED", "1:0"))["accepted"],
            0,
        )

    def test_changed_input_stops_before_env_and_preserves_zero_call_failure(self):
        self.plan = self.prepare()
        self.release(self.plan)
        Path(self.plan["cells"][0]["input"]).write_bytes(b"changed input")
        api, model, environment = fake_api()
        with self.assertRaisesRegex(ContractError, "input changed"):
            academic.worker(self.batch, self.plan["cells"][0]["name"], api=api)
        self.assertFalse(environment.started)
        self.assertEqual(model.calls, 0)
        evidence = collect_attempt(
            self.batch / self.plan["cells"][0]["name"] / "attempt"
        )
        self.assertEqual(evidence["budget_reserved_calls"], 0)
        self.assertEqual(evidence["observed_native_returns"], 0)

    def test_changed_scientific_profile_cannot_start_native_worker(self):
        plan = self.prepare()
        self.release(plan)
        plan["parameters"]["TimeLimit"] = 10
        (self.batch / "plan.json").write_text(json.dumps(plan))
        api, model, _ = fake_api()
        with self.assertRaisesRegex(ContractError, "configuration changed"):
            academic.worker(self.batch, plan["cells"][0]["name"], api=api)
        self.assertEqual(model.calls, 0)

    def test_cached_root_vector_cannot_be_swapped_in_the_collection(self):
        self.plan = self.prepare()
        self.release(self.plan)
        api, _, _ = fake_api()
        name = self.plan["cells"][0]["name"]
        academic.worker(self.batch, name, api=api)
        path = self.batch / name / "result.json"
        report = load_json(path)
        report["root_point"]["root_vector"]["sha256"] = "0" * 64
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ContractError, "native evidence"):
            academic.collect(self.batch, self.observed())

    def test_repeated_parent_and_unknown_alias_are_rejected(self):
        for aliases in (["E0", "E0"], ["E0", "E1", "E2"], ["UNKNOWN"]):
            with self.subTest(aliases=aliases), self.assertRaises(ContractError):
                self.prepare(aliases=aliases)
        self.assertFalse(self.batch.exists())

    def test_fresh_batch_does_not_overwrite_the_previous_attempt(self):
        self.prepare()
        old = (self.batch / "plan.json").read_bytes()
        with self.assertRaises(FileExistsError):
            self.prepare()
        self.assertEqual((self.batch / "plan.json").read_bytes(), old)

    def test_scripts_have_one_native_call_and_the_approved_resources(self):
        plan = self.prepare()
        for cell in plan["cells"]:
            script = Path(cell["script"]).read_text()
            for item in (
                "--nodes=1",
                "--ntasks=1",
                "--cpus-per-task=64",
                "--mem=192G",
                "--time=12:00:00",
                "--no-requeue",
                "-I -B",
            ):
                self.assertIn(item, script)
            self.assertNotIn("NumNodes=", script)
            self.assertNotIn("--gpus", script)
            self.assertEqual(script.count("exec srun"), 1)
        self.assertEqual(plan["maximum_native_calls"], 2)

    def test_denied_release_has_no_scheduler_or_directory_side_effect(self):
        self.prepare()
        calls = []
        with self.assertRaisesRegex(ContractError, "approval"):
            academic.run(
                self.batch,
                academic.ACK,
                "PENDING_AUTHOR_CLI_RELEASE",
                run_client=lambda *a: calls.append(a),
            )
        self.assertEqual(calls, [])
        self.assertFalse((self.batch / "release.json").exists())

    def runner(self, *, queue=None, ambiguous=False, fail_second=False):
        self.calls, self.submitted = [], []
        queues = iter(queue or ["", ""])

        def invoke(argv, folder, label, environment):
            self.calls.append((argv, label))
            if argv[0] == "squeue":
                return next(queues, "")
            if argv[0] == "sbatch":
                self.submitted.append(argv)
                if fail_second and len(self.submitted) == 2:
                    raise subprocess.TimeoutExpired(argv, 60)
                return (
                    "unrecognized response"
                    if ambiguous
                    else str(100 + len(self.submitted)) + ";ufrn"
                )
            return f"{argv[4]}|COMPLETED|0:0|1|cpu=64,mem=192G,node=1|test-node|\n"

        return invoke

    def test_other_project_held_job_is_counted_without_being_cancelled(self):
        self.prepare()
        runner = self.runner(
            queue=["2303214|PENDING|other-project", "2303214|PENDING|other-project"]
        )
        report = academic.run(
            self.batch,
            academic.ACK,
            "invented-release",
            run_client=runner,
            wait=lambda s: None,
        )
        self.assertEqual(len(self.submitted), 2)
        self.assertEqual(
            report["job_ids"],
            {"E0-root_relaxation": "101", "E1-root_relaxation": "102"},
        )
        self.assertGreaterEqual(sum(argv[0] == "squeue" for argv, _ in self.calls), 2)
        self.assertFalse(
            any(argv[0] in ("scancel", "scontrol", "srun") for argv, _ in self.calls)
        )
        self.assertEqual(report["accepted"], 0)

    def test_full_queue_waits_and_uses_a_slot_only_after_it_is_available(self):
        self.prepare()
        runner = self.runner(
            queue=["9|PENDING|one\n10|RUNNING|two", "9|PENDING|one", "9|PENDING|one"]
        )
        academic.run(
            self.batch,
            academic.ACK,
            "invented-release",
            run_client=runner,
            wait=lambda s: None,
        )
        self.assertEqual([argv[0] for argv, _ in self.calls[:2]], ["squeue", "squeue"])
        self.assertEqual(len(self.submitted), 2)

    def test_uncertain_first_submission_is_not_retried(self):
        self.prepare()
        runner = self.runner(ambiguous=True)
        with self.assertRaisesRegex(ContractError, "Unknown submission"):
            academic.run(
                self.batch, academic.ACK, "invented-release", run_client=runner
            )
        self.assertEqual(len(self.submitted), 1)
        self.assertTrue(
            (self.batch / "E0-root_relaxation/submission-intent.json").exists()
        )
        self.assertEqual(
            load_json(self.batch / "controller-error.json")["known_job_ids"], {}
        )

    def test_partial_submission_retains_first_id_and_never_retries_second(self):
        self.prepare()
        runner = self.runner(fail_second=True)
        with self.assertRaises(subprocess.TimeoutExpired):
            academic.run(
                self.batch, academic.ACK, "invented-release", run_client=runner
            )
        self.assertEqual(len(self.submitted), 2)
        self.assertEqual(
            load_json(self.batch / "controller-error.json")["known_job_ids"],
            {"E0-root_relaxation": "101"},
        )
        with self.assertRaises(FileExistsError):
            academic.run(
                self.batch, academic.ACK, "invented-release", run_client=runner
            )
        self.assertEqual(len(self.submitted), 2)

    def test_accounting_requires_parent_terminal_row_and_separates_steps(self):
        self.assertIsNone(
            academic.accounting("101|PENDING|0:0|0||None assigned|", "101")
        )
        self.assertIsNone(academic.accounting("", "101"))
        observed = academic.accounting(
            "101.batch|COMPLETED|0:0|1||n|1\n101|CANCELLED by 1271|0:0|0||n|", "101"
        )
        self.assertEqual(observed["state"], "CANCELLED")

    def test_collection_checks_the_actual_native_job_id(self):
        self.plan = self.prepare()
        self.release(self.plan)
        api, _, _ = fake_api()
        academic.worker(self.batch, self.plan["cells"][0]["name"], api=api)
        wrong = self.observed()
        wrong[self.plan["cells"][0]["name"]]["job_id"] = "999"
        with self.assertRaisesRegex(ContractError, "another scheduler job"):
            academic.collect(self.batch, wrong)

    def test_read_only_follow_up_collects_without_submitting_or_optimizing(self):
        self.plan = self.prepare()
        self.release(self.plan)
        api, model, _ = fake_api()
        name = self.plan["cells"][0]["name"]
        academic.worker(self.batch, name, api=api)
        durable_json(self.batch / name / "submission.json", {"job_id": "101"})
        calls = []

        def reader(argv, *_):
            calls.append(argv)
            return "101|COMPLETED|0:0|1|cpu=64,mem=192G,node=1|test-node|\n"

        result = academic.collect_live(self.batch, run_client=reader)
        self.assertEqual(result["accepted"], 1)
        self.assertTrue(Path(result["return_file"]).is_file())
        self.assertEqual([argv[0] for argv in calls], ["sacct"])
        self.assertEqual(model.calls, 1)

    def test_unknown_resources_and_changed_stage_are_not_silently_accepted(self):
        plan = self.prepare()
        for name, value in (("stage", "evaluation"), ("maximum_native_calls", 3)):
            changed = copy.deepcopy(plan)
            changed[name] = value
            with self.subTest(name=name), self.assertRaises(ContractError):
                academic.validate_plan(changed, self.batch)
        plan["cells"][0]["resources"]["memory_GiB"] = 4
        with self.assertRaisesRegex(ContractError, "Resource"):
            academic.validate_plan(plan, self.batch)


if __name__ == "__main__":
    unittest.main()
