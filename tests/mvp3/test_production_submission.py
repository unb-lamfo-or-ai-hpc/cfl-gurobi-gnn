"""Offline scheduler doubles; never executes sbatch/squeue, native SDK or HPC."""

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

path = (
    Path(__file__).resolve().parents[2]
    / "scripts/mvp3/submit_production_qualification.py"
)
spec = importlib.util.spec_from_file_location("author_submit", path)
subject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subject)


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        (self.folder / "bundle").mkdir()
        (self.folder / "bundle/bundle-manifest.json").write_text("invented manifest")
        (self.folder / "plan.json").write_text("invented sealed plan")
        for profile in subject.PROFILES:
            (self.folder / (profile + ".sbs")).write_text(
                "invented script; never executed"
            )
        self.config = dict(
            plan_directory=str(self.folder),
            bundle=str(self.folder / "bundle"),
            plan_sha256=subject.sha(self.folder / "plan.json"),
            manifest_sha256=subject.sha(self.folder / "bundle/bundle-manifest.json"),
            script_sha256={
                p: subject.sha(self.folder / (p + ".sbs")) for p in subject.PROFILES
            },
            runtime_source="a" * 40,
            qualification_id="b" * 32,
            user="invented-user",
            cluster="invented-cluster",
        )
        self.calls = []
        self.fail_label = None
        self.queue = ""
        self.responses = {
            "submit-intel-256": "101",
            "submit-intel-512": "102;invented-cluster",
        }

    def checker(self, config):
        subject.artifacts(config)
        return {"approval_reference": "plan-only-native-not-granted"}

    def runner(self, argv, folder, label, environment):
        self.calls.append((argv, label, environment))
        self.assertEqual(folder, self.folder / "author-cli-20261130-01")
        self.assertFalse(any(k.startswith(("SBATCH_", "SRUN_")) for k in environment))
        self.assertNotIn("SLURM_CLUSTERS", environment)
        if label == self.fail_label:
            raise subprocess.TimeoutExpired(argv, 60)
        if label == "own-jobs-before":
            return self.queue
        return self.responses.get(label, "test-only passed; no job submitted")

    def invoke(self, ack=None, reference="author-specific-test-release"):
        return subject.submit(
            self.config,
            subject.ACK if ack is None else ack,
            reference,
            check=self.checker,
            run=self.runner,
        )

    def test_no_author_release_means_no_directory_or_scheduler_command(self):
        with self.assertRaisesRegex(ValueError, "Explicit author release"):
            self.invoke(ack="PENDING")
        self.assertEqual(self.calls, [])
        self.assertFalse((self.folder / "author-cli-20261130-01").exists())

    def test_changed_plan_stops_before_any_scheduler_command(self):
        (self.folder / "plan.json").write_text("changed")
        with self.assertRaisesRegex(ValueError, "Plan changed"):
            self.invoke()
        self.assertEqual(self.calls, [])

    def test_pending_reference_is_refused_even_with_attestation_flag(self):
        with self.assertRaisesRegex(ValueError, "Specific author release"):
            self.invoke(reference="PENDING_AUTHOR_CLI_RELEASE")
        self.assertEqual(self.calls, [])
        self.assertFalse((self.folder / "author-cli-20261130-01").exists())

    def test_active_own_job_stops_before_test_or_submission(self):
        self.queue = "99|RUNNING|unrelated"
        with self.assertRaisesRegex(ValueError, "Other own jobs"):
            self.invoke()
        self.assertEqual([x[1] for x in self.calls], ["own-jobs-before"])
        failure = json.loads(
            (self.folder / "author-cli-20261130-01/submission-failure.json").read_text()
        )
        self.assertEqual(failure["native_optimization_calls_observed"], 0)

    def test_test_only_failure_prevents_all_submissions_without_retry(self):
        self.fail_label = "test-only-intel-512"
        with self.assertRaises(subprocess.TimeoutExpired):
            self.invoke()
        self.assertEqual(
            [x[1] for x in self.calls],
            ["own-jobs-before", "test-only-intel-256", "test-only-intel-512"],
        )
        self.assertFalse((self.folder / "operator-submission-intent.json").exists())

    def test_success_has_two_checks_then_two_submissions_and_unknown_native_count(self):
        with patch.dict(
            os.environ,
            {
                "SBATCH_PARTITION": "bad",
                "SRUN_CPU_BIND": "bad",
                "SLURM_CLUSTERS": "bad",
            },
        ):
            result = self.invoke()
            self.assertEqual(os.environ["SBATCH_PARTITION"], "bad")
        self.assertEqual(
            [x[1] for x in self.calls],
            [
                "own-jobs-before",
                "test-only-intel-256",
                "test-only-intel-512",
                "submit-intel-256",
                "submit-intel-512",
            ],
        )
        self.assertEqual(sum("--test-only" in x[0] for x in self.calls), 2)
        self.assertEqual(sum("--parsable" in x[0] for x in self.calls), 2)
        value = json.loads(result.read_text())
        self.assertEqual(value["job_ids"], {"intel-256": "101", "intel-512": "102"})
        self.assertIsNone(value["native_optimization_calls_observed"])
        self.assertEqual(
            value["plan_preparation_reference_preserved"],
            "plan-only-native-not-granted",
        )
        self.assertTrue((self.folder / "operator-submission-intent.json").exists())

    def test_timeout_after_first_submit_never_retries_or_submits_second(self):
        self.fail_label = "submit-intel-256"
        with self.assertRaises(subprocess.TimeoutExpired):
            self.invoke()
        self.assertEqual(sum("--parsable" in x[0] for x in self.calls), 1)
        value = json.loads(
            (self.folder / "author-cli-20261130-01/submission-failure.json").read_text()
        )
        self.assertTrue(value["submission_outcome_may_be_unknown"])
        self.assertIsNone(value["native_optimization_calls_observed"])
        self.assertTrue(value["do_not_retry_or_resubmit"])

    def test_second_submit_failure_preserves_first_job_id(self):
        self.fail_label = "submit-intel-512"
        with self.assertRaises(subprocess.TimeoutExpired):
            self.invoke()
        value = json.loads(
            (self.folder / "author-cli-20261130-01/submission-failure.json").read_text()
        )
        self.assertEqual(value["confirmed_job_ids"], {"intel-256": "101"})
        self.assertEqual(len(value["submission_requests_attempted"]), 2)

    def test_existing_operator_namespace_blocks_duplicate_execution(self):
        result = self.invoke()
        original = result.read_bytes()
        calls = len(self.calls)
        with self.assertRaises(FileExistsError):
            self.invoke()
        self.assertEqual(len(self.calls), calls)
        self.assertEqual(result.read_bytes(), original)

    def test_unexpected_cluster_response_stops_before_second_job(self):
        self.responses["submit-intel-256"] = "101;other-cluster"
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.invoke()
        self.assertEqual(sum("--parsable" in x[0] for x in self.calls), 1)

    def test_script_change_after_scheduler_validation_blocks_submission(self):
        def changed_after_test(argv, folder, label, environment):
            result = self.runner(argv, folder, label, environment)
            if label == "test-only-intel-512":
                (self.folder / "intel-256.sbs").write_text("changed after test-only")
            return result

        with self.assertRaisesRegex(ValueError, "Script changed"):
            subject.submit(
                self.config,
                subject.ACK,
                "author-specific-test-release",
                check=self.checker,
                run=changed_after_test,
            )
        self.assertEqual(sum("--parsable" in x[0] for x in self.calls), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
