"""Offline cases for the paired CPU ledger, telemetry and large partial Starts."""

import json
import os
import runpy
import shutil
import subprocess
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from fixtures import model

from cfl_gnn.mvp3.collection import collect_attempt
from cfl_gnn.mvp3.contract import ContractError, load_json
from cfl_gnn.mvp3.evaluation import EvaluationStore, cpu_only, cpu_plan, native_start
from cfl_gnn.mvp3.journal import AttemptStore, scan_journal
from cfl_gnn.mvp3.matrix import DescriptionMatrix, streamed_identity
from cfl_gnn.mvp3.records import _validate_start

BUNDLE = Path(__file__).resolve().parents[2] / "configs/mvp3/v1"
OPERATOR = BUNDLE.parents[2] / "scripts/mvp3/run_s4_cpu.py"
LAUNCHER = OPERATOR.with_name("launch_s4_npad.sh")
TEST_BASH = os.environ.get("S4_TEST_BASH") or (
    shutil.which("bash") if os.name == "posix" else None
)


class CpuEvaluationTests(unittest.TestCase):
    def test_cpu_graph_population_walks_original_rows(self):
        class GraphMatrixFixture(DescriptionMatrix):
            def rows(self):
                for row in super().rows():
                    visited.append(row["rhs"])
                    yield row

        populate = runpy.run_path(str(OPERATOR))["populate_graph"]
        description = model()
        identity = streamed_identity(DescriptionMatrix(description))
        visited = []
        graph = GraphMatrixFixture(description)
        self.assertIs(populate(graph, identity), graph)
        self.assertEqual(visited, [row["rhs"] for row in description["rows"]])
        with self.assertRaises(ContractError):
            populate(graph, {**identity, "rows": identity["rows"] + 1})

    def test_recovery_retains_solves_and_only_replaces_confirmed_graph_failures(self):
        operator = runpy.run_path(str(OPERATOR))
        recovery = operator["recovery_selection"]
        plan = cpu_plan(BUNDLE)
        cells = [
            cell
            for cell in plan["cells"]
            if (cell["alias"], cell["method"])
            in {("E14", "B"), ("E14", "R"), ("E14", "G"), ("E17", "G"), ("H0", "G")}
        ]
        with TemporaryDirectory() as directory:
            run = Path(directory)
            states = {}
            for job, alias, method, state in (
                ("1", "E14", "B", "COMPLETED"),
                ("2", "E14", "R", "COMPLETED"),
                ("3", "E14", "G", "FAILED"),
                ("4", "E17", "G", "FAILED"),
            ):
                states[job] = state
                folder = run / f"{alias}-{method}"
                folder.mkdir()
                (folder / "submission.json").write_text(json.dumps({"job_id": job}))
                if method == "G":
                    (folder / f"slurm-{job}.err").write_text(
                        "ValueError: Geometria ou atributos inválidos", encoding="utf-8"
                    )
                if job == "4":
                    (folder / "attempt").mkdir()
                    (folder / "attempt/optimize.intent.json").touch()
            with patch.dict(recovery.__globals__, {"slurm_states": lambda _: states}):
                selected, preserved, replaced = recovery(run, cells)
                self.assertEqual(
                    [cell["cell_id"] for cell in selected],
                    ["evaluation/E14/G", "evaluation/H0/G"],
                )
                self.assertEqual(
                    set(preserved),
                    {"evaluation/E14/B", "evaluation/E14/R", "evaluation/E17/G"},
                )
                self.assertEqual(replaced["evaluation/E14/G"]["job_id"], "3")
                (run / "E14-G/submission-intent.json").touch()
                (run / "E14-G/submission.json").unlink()
                with self.assertRaisesRegex(ContractError, "uncertain submission"):
                    recovery(run, cells)

    @unittest.skipUnless(TEST_BASH, "Requires Bash")
    def test_npad_launcher_passes_arguments_to_both_commands(self):
        with TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            base = project.as_posix()
            if os.name == "nt":
                base = f"/{base[0].lower()}{base[2:]}"
            relative_stage = "incoming/s4-cpu-pr109-test/scripts/mvp3"
            script = project / relative_stage / LAUNCHER.name
            script.parent.mkdir(parents=True)
            licence = project / "test.lic"
            licence.touch()
            script.write_text(
                LAUNCHER.read_text()
                .replace(
                    "base=/home/vrrcelestino/cfl-gurobi-gnn-mvp30",
                    f'base="{base}"',
                )
                .replace(
                    "GRB_LICENSE_FILE=/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic",
                    f'GRB_LICENSE_FILE="{base}/test.lic"',
                ),
                encoding="utf-8",
                newline="\n",
            )
            fake_python = (
                project
                / "runs/66f6137379c6/environment-b99fa40b5b21-01/venv/bin/python"
            )
            fake_python.parent.mkdir(parents=True)
            fake_python.write_text(
                """#!/bin/bash
set -eu
if [[ "$3" == -c ]]; then exit 0; fi
printf '%s\n' "$@" >"$S4_FIXTURE/$4.args"
case "$4" in
  prepare)
    mkdir -- "$8"
    touch -- "$8/config.json" "$8/plan.json"
    ;;
  dispatch)
    for ((i=0; i<100; i++)); do
      if [[ -f "$S4_FIXTURE/done" ]]; then exit 0; fi
      sleep 0.1
    done
    exit 1
    ;;
  *) exit 2 ;;
esac
""",
                encoding="utf-8",
                newline="\n",
            )
            fake_python.chmod(0o700)
            run = f"{base}/runs/s4-pr109-20261213-01"
            try:
                result = subprocess.run(
                    [
                        TEST_BASH,
                        f"{base}/{relative_stage}/{LAUNCHER.name}",
                        "launch",
                        "0",
                    ],
                    env={**os.environ, "S4_FIXTURE": base},
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=True,
                )
                prepare = (project / "prepare.args").read_text().splitlines()
                dispatch = (project / "dispatch.args").read_text().splitlines()
                self.assertEqual(
                    prepare[3:8], ["prepare", "--base", base, "--run", run]
                )
                self.assertEqual(len(prepare), 26)
                self.assertNotIn("+", prepare)
                self.assertEqual(
                    dispatch[3:],
                    [
                        "dispatch",
                        run,
                        "--external-sessions",
                        "0",
                        "--acknowledgement",
                        "AUTHOR_APPROVES_45_CPU_EVALUATION_CELLS_AND_DECLARED_GUROBI_SESSIONS",
                    ],
                )
                self.assertIn(f"run_directory={run}\n", result.stdout)
                self.assertIn(f"return_file={run}/collection.json", result.stdout)
            finally:
                (project / "done").touch()

    def test_dispatch_counts_own_in_flight_and_other_jobs_separately(self):
        capacity = runpy.run_path(str(OPERATOR))["dispatch_capacity"]
        self.assertEqual(capacity(set(), set(), 0, 0, 2), 2)
        self.assertEqual(capacity({"11"}, {"11"}, 1, 0, 2), 1)
        self.assertEqual(capacity(set(), {"11"}, 1, 0, 2), 1)
        self.assertEqual(capacity({"12"}, set(), 0, 0, 2), 1)
        self.assertEqual(capacity({"12"}, {"11"}, 1, 0, 2), 0)
        self.assertEqual(capacity(set(), set(), 0, 1, 2), 1)
        self.assertEqual(capacity({"12", "13"}, set(), 0, 0, 2), 0)

    def test_frozen_plan_uses_cpu_and_retains_all_paired_orders(self):
        plan = cpu_plan(BUNDLE)
        self.assertEqual(set(plan["devices"].values()), {"cpu"})
        self.assertEqual(
            Counter(r["method"] for r in plan["cells"]), {"B": 15, "R": 15, "G": 15}
        )
        self.assertEqual(
            Counter(r["resource_profile"] for r in plan["cells"]),
            {"easy": 12, "medium": 15, "hard": 18},
        )
        self.assertEqual(plan["parameters"]["TimeLimit"], 28_800)
        self.assertEqual(plan["maximum_active_cells"], 2)
        self.assertEqual(plan["maximum_active_cells_per_parent"], 1)
        for index in range(15):
            block = [r for r in plan["cells"] if r["block"] == index]
            self.assertEqual(len({r["alias"] for r in block}), 1)
            self.assertEqual(
                [r["method"] for r in block],
                [list("BRG"), list("RGB"), list("GBR")][index % 3],
            )

    def test_gpu_allocations_are_rejected(self):
        cpu_only({"CUDA_VISIBLE_DEVICES": "-1"})
        for field in ("CUDA_VISIBLE_DEVICES", "SLURM_JOB_GPUS", "SLURM_STEP_GPUS"):
            with self.subTest(field=field), self.assertRaises(ContractError):
                cpu_only({field: "0"})

    def test_cpu_start_uses_original_column_bounds_and_no_treatment_for_b(self):
        matrix = SimpleNamespace(
            variables=[
                {"name": f"x{i}", "domain": "B", "lower": 0, "upper": 1}
                for i in range(20)
            ]
        )
        matrix.variables[11]["upper"] = 0
        identity = {
            "variables": 20,
            "model_sha256": "a" * 64,
            "variable_order_sha256": "b" * 64,
        }
        b = native_start({"key": {"method": "B"}}, identity, matrix, None)
        _validate_start(b)
        self.assertFalse(b["support"])
        g = {"key": {"method": "G"}}
        artifact = {
            "device": "cpu",
            "root_sha256": "c" * 64,
            "assignments": [[10, 1], [11, 0]],
        }
        start = native_start(g, identity, matrix, artifact)
        _validate_start(start)
        self.assertEqual(
            [row["variable_name"] for row in start["support"]], ["x10", "x11"]
        )
        with self.assertRaises(ContractError):
            native_start(g, identity, matrix, {**artifact, "device": "cuda"})
        with self.assertRaises(ContractError):
            native_start(g, identity, matrix, {**artifact, "assignments": [[11, 1]]})

    def test_large_start_is_sealed_outside_the_journal_frame(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "attempt"
            binding = {"key": {"attempt": "S4-test", "method": "G"}}
            store = AttemptStore(
                folder,
                binding,
                event_limit=16,
                artifact_bytes_limit=10**6,
                candidate_limit=1,
            )
            start = {
                "key": binding["key"],
                "support": [{"name": "x" * 100, "position": i} for i in range(10_000)],
            }
            self.assertIsNotNone(store.append_start(start))
            store.close("offline_test")
            self.assertEqual(load_json(folder / "partial-start.json")["record"], start)
            self.assertEqual(scan_journal(folder)["frames"][0]["support_count"], 10_000)
            self.assertEqual(collect_attempt(folder)["observed_native_returns"], 0)
            with (folder / "partial-start.json").open("ab") as stream:
                stream.write(b"\n")
            with self.assertRaises(ContractError):
                collect_attempt(folder)

    def test_gap_crossings_are_retained_within_the_same_sample_second(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "attempt"
            store = EvaluationStore(
                folder,
                {"key": {"attempt": "S4-test"}},
                [0.1, 0.05],
                event_limit=16,
                artifact_bytes_limit=10**6,
                candidate_limit=1,
            )
            for ordinal, bound in enumerate((70, 71, 90, 95, 97), 1):
                store.append(
                    {
                        "kind": "native_callback",
                        "where": "MIP",
                        "callback_ordinal": ordinal,
                        "native_runtime": {"value": ordinal / 10},
                        "OBJBST": {"value": 100},
                        "OBJBND": {"value": bound},
                    }
                )
            store.close("offline_test")
            self.assertEqual(
                [r["callback_ordinal"] for r in scan_journal(folder)["frames"]],
                [1, 3, 4],
            )
