"""M9-only admission and queued handoff, using invented API and Slurm responses."""

# ruff: noqa: E402 -- source-only offline checks
import ast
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

from cfl_gnn.mvp3 import native_m9_supplement as native
from cfl_gnn.mvp3.audit import AuditPolicy, audit_point
from cfl_gnn.mvp3.contract import ContractError, approved_contract
from cfl_gnn.mvp3.journal import AttemptStore, file_sha256
from cfl_gnn.mvp3.matrix import DescriptionMatrix

spec = importlib.util.spec_from_file_location(
    "supplement_m9", ROOT / "scripts/mvp3/supplement_m9.py"
)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class M9SupplementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.input = self.folder / "tiny.mps"
        self.input.write_bytes(b"invented API model only")
        self.api, self.model, self.environment = fake_api()
        self.model.defaults["IntegralityFocus"] = 0
        self.model.parameters["IntegralityFocus"] = 0
        self.api.GRB.Param.IntegralityFocus = "IntegralityFocus"
        self.binding = dict(
            source_commit="a" * 40,
            input_sha256=file_sha256(self.input),
            mode="m9_supplement",
            repair_policy=copy.deepcopy(cli.POLICY),
            key=dict(
                parent_id="CFL_medium_instance_9",
                stage="incumbent",
                method=None,
                seed=42,
                attempt="M9-offline-test",
            ),
        )

    def store(self):
        store = AttemptStore(
            self.folder / "attempt",
            self.binding,
            event_limit=20,
            artifact_bytes_limit=1000000,
            candidate_limit=1,
        )
        self.addCleanup(
            lambda: store.close("test") if store.stream is not None else None
        )
        return store

    def session(self, store, profile=None):
        permit = native.NativePermit(
            "a" * 40,
            self.binding["input_sha256"],
            "author-test-double",
            self.binding["mode"],
        )
        return native.NativeSession(
            self.api,
            self.input,
            permit,
            store,
            profile or cli.profile(),
            AuditPolicy(),
            bundle_path="invented",
        )

    def bundle(self):
        return dict(
            catalogue=dict(
                parents=[
                    dict(
                        original_id=self.binding["key"]["parent_id"],
                        stored_sha256=self.binding["input_sha256"],
                    )
                ]
            ),
            plan=dict(cells=[self.binding["key"]]),
        )

    def test_single_native_double_call_uses_exact_supplementary_profile(self):
        store = self.store()
        with (
            patch.object(native, "load_bundle", return_value=self.bundle()),
            self.session(store) as session,
        ):
            result = session.optimize_once()
            with self.assertRaises(ContractError):
                session.optimize_once()
        self.assertEqual(self.model.calls, 1)
        self.assertEqual(self.model.parameters["TimeLimit"], 43200)
        self.assertEqual(self.model.parameters["IntegralityFocus"], 1)
        self.assertEqual(self.model.ModelSense, 1)
        self.assertEqual(result["final_audit"]["status"], "qualified")

    def test_other_parent_is_rejected_before_environment(self):
        self.binding["key"]["parent_id"] = "CFL_medium_instance_2"
        with (
            patch.object(native, "load_bundle", return_value=self.bundle()),
            self.assertRaises(ContractError),
        ):
            self.session(self.store()).__enter__()
        self.assertFalse(self.environment.started)

    def test_primary_mode_is_rejected_before_environment(self):
        self.binding["mode"] = "primary"
        with self.assertRaises(ContractError):
            self.session(self.store()).__enter__()
        self.assertFalse(self.environment.started)

    def test_profile_and_policy_drift_are_rejected(self):
        for label, change in [
            ("focus", {"IntegralityFocus": 0}),
            ("time", {"TimeLimit": 86400}),
            ("seed", {"Seed": 43}),
            ("tolerance", {"FeasibilityTol": 1e-4}),
        ]:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as folder:
                store = AttemptStore(
                    Path(folder) / "attempt",
                    self.binding,
                    event_limit=20,
                    artifact_bytes_limit=1000000,
                    candidate_limit=1,
                )
                with (
                    patch.object(native, "load_bundle", return_value=self.bundle()),
                    self.assertRaises(ContractError),
                ):
                    self.session(store, {**cli.profile(), **change}).__enter__()
                store.close("rejected")
        self.assertFalse(self.environment.started)

    def test_policy_cannot_expand_call_budget(self):
        self.binding["repair_policy"]["maximum_native_calls"] = 2
        with (
            patch.object(native, "load_bundle", return_value=self.bundle()),
            self.assertRaises(ContractError),
        ):
            self.session(self.store()).__enter__()
        self.assertFalse(self.environment.started)

    def test_historical_optimisation_and_audit_methods_are_identical(self):
        def methods(path):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            klass = next(
                n
                for n in tree.body
                if isinstance(n, ast.ClassDef) and n.name == "NativeSession"
            )
            return {
                n.name: ast.dump(n, include_attributes=False)
                for n in klass.body
                if isinstance(n, ast.FunctionDef) and n.name != "__enter__"
            }

        self.assertEqual(
            methods(ROOT / "src/cfl_gnn/mvp3/native_capture_v2.py"),
            methods(ROOT / "src/cfl_gnn/mvp3/native_m9_supplement.py"),
        )

    def test_only_time_and_integrality_focus_change_from_primary(self):
        primary = approved_contract()["solver"]["profiles"]["incumbent"]
        self.assertEqual(
            {
                k: v
                for k, v in cli.profile().items()
                if k not in ("TimeLimit", "IntegralityFocus")
            },
            {
                k: v
                for k, v in primary.items()
                if k not in ("TimeLimit", "IntegralityFocus")
            },
        )
        self.assertEqual(
            AuditPolicy().tolerances(),
            dict(row=1e-6, bound=1e-6, integrality=1e-5, objective=1e-6),
        )

    def test_rounding_capacity_leakage_is_not_silently_accepted(self):
        y = 1.296620221352962e-7
        matrix = DescriptionMatrix(
            dict(
                effective_sense="MINIMIZE",
                declared_sense="MAXIMIZE",
                objective_constant=0.0,
                variables=[
                    dict(name="y", domain="B", lower=0.0, upper=1.0, objective=0.0),
                    dict(name="flow", domain="C", lower=0.0, upper=None, objective=1.0),
                ],
                rows=[
                    dict(
                        name="capacity",
                        sense="<=",
                        rhs=0.0,
                        terms=[[0, -800.0], [1, 1.0]],
                    )
                ],
            )
        )
        result = audit_point(
            matrix, [y, 800 * y], AuditPolicy(), native_objective=800 * y
        )
        self.assertEqual(result["status"], "unqualified")
        self.assertAlmostEqual(result["audit"]["row_max_violation"]["value"], 800 * y)
        self.assertEqual(result["rounding"]["changed_count"], 1)

    def test_limits_and_between_batch_gap_wait(self):
        rows = cli.parse_queue(
            "1|RUNNING|s2-M11-incumbent\n2|PENDING|s2-M12-incumbent\n9|RUNNING|mvp3-P0"
        )
        self.assertEqual(cli.admission(rows, {"1", "2"}, False), ["1", "2"])
        self.assertIsNone(cli.admission(rows, {"1"}, False))
        self.assertIsNone(cli.admission([], set(), False))
        self.assertEqual(cli.admission([], set(), True), [])
        self.assertIsNone(
            cli.admission(
                [[str(i), "PENDING", "s2-M" + str(i)] for i in range(1, 6)],
                {str(i) for i in range(1, 6)},
                False,
            )
        )
        self.assertIsNone(
            cli.admission(
                [[str(i), "RUNNING", "mvp3-P0"] for i in range(1, 11)], set(), True
            )
        )

    def test_new_job_held_on_queue_drift(self):
        rows = [["10", "PENDING", "s2-supp-M9"], ["11", "RUNNING", "s2-M15-incumbent"]]
        with self.assertRaises(ContractError):
            cli.held_release_check(rows, "10", ["1", "2"])
        cli.held_release_check(
            [["10", "PENDING", "s2-supp-M9"], ["2", "RUNNING", "s2-M14-incumbent"]],
            "10",
            ["1", "2"],
        )

    def test_job_resources_and_no_requeue(self):
        script = cli.script(Path("/dedicated/m9"), "M9", Path("/existing/python"))
        for value in [
            "#SBATCH --time=14:00:00",
            "#SBATCH --nodes=1",
            "#SBATCH --ntasks=1",
            "#SBATCH --cpus-per-task=64",
            "#SBATCH --mem=192G",
            "#SBATCH --no-requeue",
        ]:
            self.assertIn(value, script)
        self.assertNotIn("NumNodes", script)

    def controller(self, scenario="success"):
        output = self.folder / "run"
        output.mkdir()
        cell = output / "M9"
        cell.mkdir()
        (output / "plan.json").write_text(
            json.dumps(
                dict(
                    cells=[
                        dict(
                            alias="M9", parent=dict(original_id="CFL_medium_instance_9")
                        )
                    ]
                )
            )
        )
        (cell / "result.json").write_text("{}")
        baseline = self.folder / "baseline"
        roots = baseline / "medium-roots-M0-M29-01"
        roots.mkdir(parents=True)
        identity = dict(model_sha256="test-identity")
        (roots / "medium-progress.json").write_text(
            json.dumps(
                dict(
                    cells=[
                        dict(parent_id="CFL_medium_instance_9", model_identity=identity)
                    ]
                )
            )
        )
        calls = []
        queries = 0

        def client(argv, *args):
            nonlocal queries
            calls.append(argv)
            if argv[0] == "squeue":
                queries += 1
                if scenario == "waiting" and queries <= 2:
                    return "\n".join(
                        f"{job}|PENDING|s2-M{job}-incumbent" for job in range(101, 106)
                    )
                if queries == (3 if scenario == "waiting" else 1):
                    return "101|RUNNING|s2-M13-incumbent\n102|PENDING|s2-M14-incumbent\n900|RUNNING|mvp3-P0"
                extra = "\n103|PENDING|s2-M15-incumbent" if scenario == "drift" else ""
                return (
                    "500|PENDING|s2-supp-M9\n102|RUNNING|s2-M14-incumbent\n900|RUNNING|mvp3-P0"
                    + extra
                )
            if argv[0] == "sbatch":
                return "ambiguous" if scenario == "ambiguous" else "500"
            if argv[0] == "scontrol":
                return ""
            return "500|COMPLETED|0:0|12|cpu=64,mem=192G,node=1|node|"

        row = dict(
            parent_id="CFL_medium_instance_9",
            model_identity=identity,
            native_returns=1,
            disposition="accepted_label",
        )
        with ExitStack() as stack:
            for obj, name, value in [
                (cli, "COHORT", baseline / "medium-labels-M0-M29-01"),
                (cli, "validate", lambda *a: None),
                (cli, "source", lambda: "a" * 40),
                (cli, "submitted_ids", lambda: {"101", "102"}),
                (cli, "baseline_finished", lambda: False),
                (cli, "collect_attempt", lambda *a: {}),
                (cli.academic, "client", client),
                (cli.academic, "cell_report", lambda *a: copy.deepcopy(row)),
            ]:
                stack.enter_context(patch.object(obj, name, value))
            stack.enter_context(
                patch.object(cli.os, "getuid", return_value=1, create=True)
            )
            if scenario in ("success", "waiting"):
                cli.run(output, wait=lambda _: None)
            else:
                with self.assertRaises(ContractError):
                    cli.run(output, wait=lambda _: None)
        return output, calls

    def test_controller_queues_after_existing_and_releases_only_new_job(self):
        output, calls = self.controller()
        submits = [c for c in calls if c[0] == "sbatch"]
        self.assertEqual(len(submits), 1)
        self.assertIn("--hold", submits[0])
        self.assertIn("--dependency=afterany:101:102", submits[0])
        self.assertEqual(
            [c for c in calls if c[0] == "scontrol"], [["scontrol", "release", "500"]]
        )
        self.assertEqual(
            json.loads((output / "collection.json").read_bytes())["accepted_labels"], 1
        )
        self.assertFalse(any(c[0] in ("scancel", "ssh", "srun") for c in calls))

    def test_ambiguous_submission_never_replays(self):
        output, calls = self.controller("ambiguous")
        self.assertEqual(sum(c[0] == "sbatch" for c in calls), 1)
        self.assertFalse(any(c[0] == "scontrol" for c in calls))
        self.assertTrue((output / "M9/submission-intent.json").is_file())

    def test_waits_repeatedly_with_immutable_receipts_then_queues_once(self):
        output, calls = self.controller("waiting")
        self.assertEqual(len(list(output.glob("queue-wait-*.json"))), 2)
        self.assertEqual(sum(c[0] == "sbatch" for c in calls), 1)
        self.assertEqual(
            json.loads((output / "driver-status.json").read_bytes())[
                "driver_exit_code"
            ],
            0,
        )

    def test_drift_preserves_held_job_and_does_not_release(self):
        output, calls = self.controller("drift")
        self.assertEqual(sum(c[0] == "sbatch" for c in calls), 1)
        self.assertFalse(any(c[0] == "scontrol" for c in calls))
        self.assertEqual(
            json.loads((output / "M9/submission.json").read_bytes())["job_id"], "500"
        )
        self.assertEqual(
            json.loads((output / "driver-status.json").read_bytes())[
                "driver_exit_code"
            ],
            1,
        )


if __name__ == "__main__":
    unittest.main()
