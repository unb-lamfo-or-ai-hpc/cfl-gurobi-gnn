"""Reproduce the observed cap on invented callbacks, without Gurobi or Slurm."""

# ruff: noqa: E402 -- source-only offline tests
import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from fake_native import fake_api

from cfl_gnn.mvp3 import native_capture_v2
from cfl_gnn.mvp3.audit import AuditPolicy
from cfl_gnn.mvp3.collection import collect_attempt
from cfl_gnn.mvp3.contract import ContractError, approved_contract
from cfl_gnn.mvp3.journal import AttemptStore, file_sha256, scan_journal
from cfl_gnn.mvp3.matrix import NativeMatrix
from cfl_gnn.mvp3.observer import NativeObserver as HistoricalObserver
from cfl_gnn.mvp3.observer_v2 import NativeObserver

spec = importlib.util.spec_from_file_location(
    "capture_repair_cli", ROOT / "scripts/mvp3/repair_medium_capture.py"
)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class CaptureV2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.input = self.folder / "tiny.mps"
        self.input.write_bytes(b"invented model; only the API double reads this")
        self.api, self.model, self.environment = fake_api()
        self.binding = {
            "source_commit": "a" * 40,
            "input_sha256": file_sha256(self.input),
            "mode": "capture_repair",
            "repair_policy": copy.deepcopy(cli.POLICY),
            "key": {
                "parent_id": "CFL_medium_instance_2",
                "stage": "incumbent",
                "method": None,
                "seed": 42,
                "attempt": "repair-test",
            },
        }

    def store(self, limit=20):
        store = AttemptStore(
            self.folder / "attempt",
            self.binding,
            event_limit=limit,
            artifact_bytes_limit=1000000,
            candidate_limit=1,
        )
        self.addCleanup(
            lambda: store.close("test") if store.stream is not None else None
        )
        return store

    def observer(self, kind=NativeObserver, limit=20, stage="incumbent"):
        self.model.ModelSense = 1
        return kind(
            self.api,
            NativeMatrix(self.model, "MAXIMIZE", 1e100),
            self.store(limit),
            stage,
        )

    def test_historical_failure_is_reproduced_and_remains_historical(self):
        observer = self.observer(HistoricalObserver, limit=1)
        observer.store.append({"kind": "prefill"})
        observer(self.model, "MIPSOL")
        self.assertTrue(self.model.terminated)
        self.assertEqual(observer.failure["type"], "CaptureLimit")

    def test_saturated_optional_progress_does_not_terminate_label_search(self):
        observer = self.observer(limit=1)
        observer.store.append({"kind": "prefill"})
        observer(self.model, "MIPSOL")
        self.assertFalse(self.model.terminated)
        self.assertIsNone(observer.failure)
        self.assertTrue(observer.summary()["journal_saturated"])

    def test_sampling_keeps_threshold_crossings_between_periodic_samples(self):
        observer = self.observer(limit=20)
        for i, dual in enumerate([89, 91, 95.5, 99.1, 99.999]):
            self.model.values.update(RUNTIME=i / 100, MIP_OBJBST=100, MIP_OBJBND=dual)
            observer(self.model, "MIP")
        self.assertEqual(
            set(observer.threshold_times), {"0.1", "0.05", "0.01", "0.0001"}
        )
        self.assertEqual(observer.threshold_times["0.1"]["seconds"], 0.01)
        self.assertEqual(observer.store.events, 5)

    def test_repeated_progress_is_bounded_and_candidates_are_not_recopied(self):
        observer = self.observer(limit=20)
        with patch.object(
            self.model, "cbGetSolution", wraps=self.model.cbGetSolution
        ) as get:
            for i in range(100):
                self.model.values["RUNTIME"] = i / 1000
                observer(self.model, "MIP")
            for _ in range(5):
                observer(self.model, "MIPSOL")
        self.assertEqual(get.call_count, 1)
        self.assertGreater(observer.suppressed_progress, 90)
        self.assertLess(observer.store.events, 10)

    def test_root_capture_is_never_silently_dropped(self):
        observer = self.observer(limit=1, stage="root_relaxation")
        observer.store.append({"kind": "prefill"})
        observer(self.model, "MIPNODE")
        self.assertTrue(self.model.terminated)
        self.assertEqual(observer.failure["reason"], "mandatory_point_event_limit")

    def bundle(self):
        key = self.binding["key"]
        return {
            "catalogue": {
                "parents": [
                    {
                        "original_id": key["parent_id"],
                        "stored_sha256": self.binding["input_sha256"],
                    }
                ]
            },
            "plan": {"cells": [key]},
        }

    def session(self, store, parameters=None):
        permit = native_capture_v2.NativePermit(
            "a" * 40,
            self.binding["input_sha256"],
            "author-test-double",
            self.binding["mode"],
        )
        return native_capture_v2.NativeSession(
            self.api,
            self.input,
            permit,
            store,
            parameters or cli.profile(),
            AuditPolicy(),
            bundle_path="invented",
        )

    def test_supplementary_session_reaudits_final_point_and_calls_once(self):
        store = self.store(limit=4)
        with (
            patch.object(native_capture_v2, "load_bundle", return_value=self.bundle()),
            self.session(store) as session,
        ):
            # Fill the journal after native admission, before the first incumbent.
            while store.events < store.event_limit:
                store.append({"kind": "synthetic_progress"})
            result = session.optimize_once()
            with self.assertRaises(ContractError):
                session.optimize_once()
        store.close("accepted_label")
        receipt = collect_attempt(store.folder)
        self.assertEqual(self.model.calls, 1)
        self.assertEqual(self.model.parameters["TimeLimit"], 43200)
        self.assertEqual(self.model.ModelSense, 1)
        self.assertEqual(result["final_audit"]["status"], "qualified")
        self.assertIsNone(result["native"]["observer"]["failure"])
        self.assertEqual(receipt["observed_native_returns"], 1)
        self.assertEqual(len(scan_journal(store.folder)["frames"]), 4)

    def test_time_extension_does_not_apply_to_a_primary_call(self):
        self.binding["mode"] = "primary"
        store = self.store()
        with (
            patch.object(native_capture_v2, "load_bundle", return_value=self.bundle()),
            self.assertRaises(ContractError),
        ):
            self.session(store).__enter__()
        self.assertFalse(self.environment.started)

    def test_other_parent_is_not_admitted_to_the_two_call_extension(self):
        self.binding["key"]["parent_id"] = "CFL_medium_instance_4"
        store = self.store()
        with (
            patch.object(native_capture_v2, "load_bundle", return_value=self.bundle()),
            self.assertRaises(ContractError),
        ):
            self.session(store).__enter__()
        self.assertFalse(self.environment.started)

    def test_changed_seed_is_not_hidden_by_time_extension(self):
        store = self.store()
        parameters = {**cli.profile(), "Seed": 43}
        with (
            patch.object(native_capture_v2, "load_bundle", return_value=self.bundle()),
            self.assertRaises(ContractError),
        ):
            self.session(store, parameters).__enter__()

    def test_repair_script_has_one_task_and_separate_wallclock_allowance(self):
        text = cli.script(Path("/dedicated/repair"), "M2", Path("/existing/python"))
        self.assertIn("#SBATCH --time=14:00:00", text)
        self.assertIn("#SBATCH --ntasks=1", text)
        self.assertIn("#SBATCH --no-requeue", text)
        self.assertNotIn("NumNodes", text)
        self.assertEqual(cli.profile()["TimeLimit"], 43200)
        primary = approved_contract()["solver"]["profiles"]["incumbent"]
        self.assertEqual(
            {k: v for k, v in cli.profile().items() if k != "TimeLimit"},
            {k: v for k, v in primary.items() if k != "TimeLimit"},
        )

    def run_controller(self, *, ambiguous=False):
        output = self.folder / "repair"
        output.mkdir()
        cells = [
            {"alias": alias, "parent": {"original_id": alias}} for alias in cli.PARENTS
        ]
        (output / "plan.json").write_text(
            json.dumps({"cells": cells}), encoding="utf-8"
        )
        identities = {a: {"model_sha256": a} for a in cli.PARENTS}
        for alias in cli.PARENTS:
            (output / alias).mkdir()
            (output / alias / "result.json").write_text("{}", encoding="utf-8")
        baseline = self.folder / "baseline"
        roots = baseline / "medium-roots-M0-M29-01"
        roots.mkdir(parents=True)
        (roots / "medium-progress.json").write_text(
            json.dumps(
                {
                    "cells": [
                        {"parent_id": a, "model_identity": identities[a]}
                        for a in cli.PARENTS
                    ]
                }
            ),
            encoding="utf-8",
        )
        calls = []
        submitted = []

        def client(argv, *_args):
            calls.append(argv[0])
            if argv[0] == "squeue":
                return "900|RUNNING|mvp3-P0"
            if argv[0] == "sbatch":
                submitted.append(argv[-1])
                return "ambiguous" if ambiguous else str(100 + len(submitted))
            job = argv[argv.index("--jobs") + 1]
            return f"{job}|COMPLETED|0:0|10|cpu=64,mem=192G,node=1|node|"

        def result(cell, *_args):
            alias = cell["parent"]["original_id"]
            return {
                "parent_id": alias,
                "model_identity": identities[alias],
                "native_returns": 1,
                "disposition": "capture_failure" if alias == "M2" else "accepted_label",
            }

        with ExitStack() as stack:
            stack.enter_context(
                patch.object(cli, "COHORT", baseline / "medium-labels-M0-M29-01")
            )
            stack.enter_context(patch.object(cli, "validate"))
            stack.enter_context(patch.object(cli, "source", return_value="a" * 40))
            stack.enter_context(
                patch.object(cli, "baseline_finished", side_effect=[False, True])
            )
            stack.enter_context(
                patch.object(cli.os, "getuid", return_value=1, create=True)
            )
            stack.enter_context(
                patch.object(cli.academic, "client", side_effect=client)
            )
            stack.enter_context(patch.object(cli, "collect_attempt", return_value={}))
            stack.enter_context(
                patch.object(cli.academic, "cell_report", side_effect=result)
            )
            if ambiguous:
                with self.assertRaises(ContractError):
                    cli.run(output, wait=lambda _t: calls.append("wait_for_baseline"))
            else:
                cli.run(output, wait=lambda _t: calls.append("wait_for_baseline"))
        return output, calls, submitted

    def test_controller_waits_then_continues_after_an_unavailable_repair(self):
        output, calls, submitted = self.run_controller()
        self.assertEqual(calls[0], "wait_for_baseline")
        self.assertEqual(len(submitted), 2)
        report = json.loads((output / "collection.json").read_bytes())
        self.assertEqual(report["accepted_labels"], 1)
        self.assertFalse(report["calls_are_within_primary_177"])
        self.assertEqual(
            json.loads((output / "driver-status.json").read_bytes())[
                "driver_exit_code"
            ],
            0,
        )

    def test_ambiguous_submission_is_preserved_without_replay(self):
        output, _calls, submitted = self.run_controller(ambiguous=True)
        self.assertEqual(len(submitted), 1)
        self.assertTrue((output / "M2/submission-intent.json").exists())
        self.assertFalse((output / "M2/submission.json").exists())
        self.assertEqual(
            json.loads((output / "driver-status.json").read_bytes())[
                "driver_exit_code"
            ],
            1,
        )


if __name__ == "__main__":
    unittest.main()
