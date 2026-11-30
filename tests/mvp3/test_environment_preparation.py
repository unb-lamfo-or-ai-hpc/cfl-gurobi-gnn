"""Environment preparation boundaries; no real venv, pip, SDK or scheduler."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/mvp3/prepare_environment.py"
SPEC = importlib.util.spec_from_file_location("environment_preparation", SCRIPT)
subject = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(subject)
LOCK = SCRIPT.parents[2] / "configs/mvp3/production/environment-20261130.lock"


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "cfl-gurobi-gnn-mvp30"
        self.run = self.root / "runs/source"
        self.bundle = self.run / "bundle"
        self.bundle.mkdir(parents=True)
        self.output = self.run / "environment-new"
        self.original = {
            n: {"version": v, "root": "invented-base", "origin": "invented-base/" + n}
            for n, v in subject.INHERITED.items()
        }
        self.discovery = {
            "source_commit": "a" * 40,
            "execution_root": str(self.root),
            "commands_failed": {},
            "inventory": {"own_jobs": []},
            "license_file_exists": True,
            "license_file_path": "invented.lic",
            "python_executable": sys.executable,
            "python_prefix": sys.prefix,
            "storage": {"data_root": "invented-data"},
            "environment_provenance": {
                "runtime_isolation": {
                    "isolated": 1,
                    "ignore_environment": 1,
                    "no_user_site": 1,
                    "user_site_enabled": False,
                },
                "gurobipy_already_imported": False,
                "gurobipy_module_origin": self.original["gurobipy"]["origin"],
            },
        }
        self.discovery_path = self.run / "discovery.json"
        self.discovery_path.write_text(json.dumps(self.discovery))
        self.args = SimpleNamespace(
            execution_root=str(self.root),
            bundle=str(self.bundle),
            discovery=str(self.discovery_path),
            output=str(self.output),
            requirements=str(LOCK),
            requirements_sha256=subject.sha(LOCK),
            discovery_content_sha256=subject.content_sha(self.discovery),
            manifest_sha256="b" * 64,
        )
        self.calls = []

    def runner(self, argv, folder, label, environment, timeout):
        self.calls.append((argv, label, environment, timeout))
        self.assertEqual(folder, self.output)
        self.assertEqual(environment["PIP_CONFIG_FILE"], os.devnull)
        self.assertFalse(any(key.startswith("PYTHON") for key in environment))
        text = "invented local process; no command executed\n"
        venv = self.output / "venv"
        if label == "verify-inheritance":
            text = json.dumps(
                {
                    "python_prefix": str(venv),
                    "gurobipy_module_origin": self.original["gurobipy"]["origin"],
                    "gurobipy_already_imported": False,
                }
            )
        elif label == "download-wheels":
            # Hash admission is tested separately with an intentionally wrong set.
            raise subprocess.CalledProcessError(1, argv)
        (folder / (label + ".log")).write_text(text)

    def prepare(self, runner=None, reader=None):
        with patch.object(subject.sys, "version_info", (3, 13, 15)):
            return subject.prepare(
                self.args,
                runner=runner or self.runner,
                reader=reader or (lambda: self.original),
                verifier=lambda *a: {"source_commit": "a" * 40},
            )

    def test_lock_is_complete_and_excludes_original_native_packages(self):
        pins = subject.parse_lock(LOCK)
        self.assertEqual(len(pins), 38)
        self.assertTrue(subject.PROTECTED.isdisjoint(pins))
        self.assertEqual(pins["pandas"], "2.2.3")

    def test_changed_lock_is_rejected_before_creating_environment(self):
        self.args.requirements_sha256 = "0" * 64
        with self.assertRaisesRegex(ValueError, "Requirements changed"):
            self.prepare()
        self.assertFalse(self.output.exists())
        self.assertEqual(self.calls, [])

    def test_changed_received_inventory_is_rejected_before_any_child(self):
        self.args.discovery_content_sha256 = "0" * 64
        with self.assertRaisesRegex(ValueError, "Discovery changed"):
            self.prepare()
        self.assertEqual(self.calls, [])

    def test_existing_attempt_is_preserved_without_retry(self):
        self.output.mkdir()
        sentinel = self.output / "old.log"
        sentinel.write_text("preserve")
        with self.assertRaisesRegex(ValueError, "Preserve existing"):
            self.prepare()
        self.assertEqual(sentinel.read_text(), "preserve")
        self.assertEqual(self.calls, [])

    def test_output_outside_run_tree_is_rejected(self):
        self.args.output = str(self.root / "incoming/environment")
        with self.assertRaisesRegex(ValueError, "inside the dedicated"):
            self.prepare()
        self.assertEqual(self.calls, [])

    def test_original_package_drift_is_rejected_before_creation(self):
        before = {
            **self.original,
            "gurobipy": {**self.original["gurobipy"], "version": "13.0.2"},
        }
        with self.assertRaisesRegex(ValueError, "selection changed"):
            self.prepare(reader=lambda: before)
        self.assertFalse(self.output.exists())

    def test_download_failure_keeps_logs_and_never_installs_or_retries(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.prepare()
        labels = [item[1] for item in self.calls]
        self.assertEqual(
            labels, ["create-venv", "verify-inheritance", "download-wheels"]
        )
        self.assertIn("--without-pip", self.calls[0][0])
        self.assertTrue((self.output / "preparation-intent.json").exists())
        failure = json.loads((self.output / "environment-failure.json").read_text())
        self.assertEqual(failure["failed_stage"], "download-wheels")
        self.assertFalse(failure["automatic_retry"])
        argv = self.calls[-1][0]
        self.assertIn("--no-deps", argv)
        self.assertIn("--require-hashes", argv)
        self.assertIn("--only-binary=:all:", argv)
        self.assertIn("--require-virtualenv", argv)
        self.assertEqual(argv[argv.index("--retries") + 1], "0")

    def complete_runner(self, argv, folder, label, environment, timeout):
        if label in ("create-venv", "verify-inheritance"):
            return self.runner(argv, folder, label, environment, timeout)
        self.calls.append((argv, label, environment, timeout))
        text = "invented command; never executed"
        if label == "download-wheels":
            for i in range(38):
                (folder / "wheels" / f"invented{i}.whl").write_bytes(b"invented")
        elif label == "scoped-import-check":
            text = json.dumps({"gurobipy_imported": False, "native_calls": 0})
        elif label == "fresh-discovery":
            fresh = {
                "source_commit": "a" * 40,
                "python_prefix": str(folder / "venv"),
                "package_versions": {
                    "gurobipy": "14.0.0",
                    "jsonschema": "4.26.0",
                    "gurobi-logtools": "4.0.1",
                },
                "native_environments_started": 0,
                "native_optimization_calls": 0,
                "Slurm_jobs_submitted": 0,
            }
            (folder / "discovery").mkdir()
            (folder / "discovery/discovery.json").write_text(json.dumps(fresh))
        (folder / (label + ".log")).write_text(text)

    def accepted_test_wheel_hash(self, path):
        if Path(path).parent.name == "wheels":
            return next(
                iter(
                    __import__("re").findall(
                        r"--hash=sha256:([0-9a-f]{64})", LOCK.read_text()
                    )
                )
            )
        return self.real_sha(path)

    def test_bad_downloaded_wheels_cannot_reach_installation(self):
        with self.assertRaisesRegex(ValueError, "Wheel set/hash/size"):
            self.prepare(runner=self.complete_runner)
        self.assertNotIn("install-supplement", [item[1] for item in self.calls])
        self.assertTrue((self.output / "environment-failure.json").exists())

    def test_complete_recipe_uses_offline_install_then_scoped_check_and_discovery(self):
        self.real_sha = subject.sha
        with patch.object(subject, "sha", side_effect=self.accepted_test_wheel_hash):
            result = self.prepare(runner=self.complete_runner)
        report = json.loads(result.read_text())
        self.assertEqual(report["status"], "prepared_not_native_qualified")
        self.assertTrue(report["original_environment_metadata_unchanged"])
        self.assertEqual(report["native_calls"], 0)
        self.assertFalse(report["scientific_release"])
        labels = [item[1] for item in self.calls]
        self.assertEqual(
            labels,
            [
                "create-venv",
                "verify-inheritance",
                "download-wheels",
                "install-supplement",
                "scoped-import-check",
                "fresh-discovery",
            ],
        )
        install = self.calls[3][0]
        self.assertIn("--no-index", install)
        self.assertIn("--ignore-installed", install)
        self.assertIn("--require-virtualenv", install)
        self.assertIn("--no-deps", install)

    def test_original_metadata_change_prevents_success_receipt(self):
        self.real_sha = subject.sha
        reads = iter((self.original, {**self.original, "unexpected": "changed"}))
        with (
            patch.object(subject, "sha", side_effect=self.accepted_test_wheel_hash),
            self.assertRaisesRegex(ValueError, "Original environment metadata changed"),
        ):
            self.prepare(runner=self.complete_runner, reader=lambda: next(reads))
        self.assertFalse((self.output / "environment-result.json").exists())
        self.assertTrue((self.output / "environment-failure.json").exists())

    def test_smoke_blocks_solver_before_importing_validators_or_parser(self):
        # The fallback prevents a real SDK import even if the primary guard fails.
        fallback = """
class NeverLoadSDK(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'gurobipy':
            raise RuntimeError('SDK fallback: primary guard failed')
sys.meta_path.insert(1, NeverLoadSDK())
import gurobipy
"""
        child = subprocess.run(
            [sys.executable, "-I", "-B", "-c", subject.SMOKE + fallback, "{}", "{}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(child.returncode, 1)
        self.assertIn("Solver import forbidden", child.stderr)
        self.assertNotIn("SDK fallback", child.stderr)
        self.assertFalse(json.loads(child.stdout)["gurobipy_imported"])

    def test_semantic_discovery_hash_preserves_strings_and_ignores_key_order(self):
        self.assertEqual(
            subject.content_sha({"a": 1, "time": "2026-11-30T17:34:32.459100+00:00"}),
            subject.content_sha({"time": "2026-11-30T17:34:32.459100+00:00", "a": 1}),
        )
        self.assertNotEqual(
            subject.content_sha({"a": True}), subject.content_sha({"a": 1})
        )


if __name__ == "__main__":
    unittest.main()
