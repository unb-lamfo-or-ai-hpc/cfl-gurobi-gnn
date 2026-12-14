"""Medium six-command scheduling with invented inputs and Slurm doubles only."""

import importlib.util
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from test_easy_queue import FakeAcademic as EasyFake

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/mvp3/medium_labels.py"
spec = importlib.util.spec_from_file_location("medium_labels", SCRIPT)
medium = importlib.util.module_from_spec(spec)
spec.loader.exec_module(medium)


class FakeAcademic(EasyFake):
    def source_identity(self, source):
        assert source == medium.SOURCE

    def prepare(self, batch, aliases, stage, source, **kwargs):
        assert stage == "incumbent" and source == medium.SOURCE
        batch.mkdir(parents=True)
        cell = aliases[0] + "-" + stage
        (batch / cell).mkdir()
        script = batch / cell / "job.sbs"
        script.write_text("invented script; never executed")
        self.batches[str(script)] = (batch, aliases[0], cell)
        return {"cells": [{"name": cell, "script": str(script)}]}

    def accounting(self, raw, job):
        batch, alias, cell = self.live.pop(job)
        retry = batch.parent.parent.name.startswith("retry-")
        failed = (
            alias == "M0" and self.failure and (not retry or self.failure == "twice")
        )
        if failed:
            error = batch / cell / "attempt"
            error.mkdir()
            medium.write(
                error / "worker-error.json",
                {
                    "exception_type": "ValueError"
                    if self.failure == "audit"
                    else "GurobiError"
                },
            )
        return {
            "job_id": job,
            "state": "FAILED" if failed else "COMPLETED",
            "exit_code": "1:0" if failed else "0:0",
        }

    def collect(self, batch, observed):
        cell = next(iter(observed))
        accepted = observed[cell]["state"] == "COMPLETED"
        row = {
            "cell": cell,
            "parent_id": "CFL_medium_instance_" + cell.split("-")[0][1:],
            "stage": "incumbent",
            "accepted": accepted,
            "disposition": "accepted_label"
            if accepted
            else "missing_or_worker_failure",
            "scheduler": observed[cell],
            "model_identity": {"test": cell.split("-")[0]},
        }
        if accepted:
            row["native_returns"] = 1
        return {"source_commit": medium.SOURCE, "cells": [row]}


class MediumLabelsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cohort = self.root / "medium-labels"
        self.cohort.mkdir()
        scope = ExitStack()
        self.addCleanup(scope.close)
        scope.enter_context(patch("builtins.print"))
        scope.enter_context(patch.object(medium, "RUN", self.root))
        scope.enter_context(patch.object(medium, "COHORT", self.cohort))
        self.roots = self.root / "medium-roots"
        (self.roots / "batch-06-M25-M29").mkdir(parents=True)
        scope.enter_context(patch.object(medium, "ROOT_COHORT", self.roots))
        medium.write(
            self.roots / "medium-progress.json",
            {
                "source_commit": medium.SOURCE,
                "stage": "root_relaxation",
                "status": "cohort_finished",
                "accepted_roots": 30,
                "cells": [
                    {
                        "parent_id": f"CFL_medium_instance_{i}",
                        "accepted": True,
                        "model_identity": {"test": f"M{i}"},
                    }
                    for i in range(30)
                ],
            },
        )
        medium.write(
            self.roots / "batch-06-M25-M29/driver-status.json", {"driver_exit_code": 0}
        )
        scope.enter_context(
            patch.object(medium.os, "getuid", return_value=7, create=True)
        )
        easy = self.root / "easy-E2-E29-01"
        easy.mkdir()
        medium.write(
            easy / "easy-progress.json",
            {"source_commit": medium.SOURCE, "easy_cohort_all_points_accepted": True},
        )
        medium.write(easy / "driver-status.json", {"driver_exit_code": 0})

    def run_six(self, api):
        for number in range(1, 7):
            medium.folder(number).mkdir()
            result = medium.work(api, number, wait=lambda _: None)
            medium.write(
                medium.folder(number) / "driver-status.json", {"driver_exit_code": 0}
            )
        return result

    def test_six_commands_cover_thirty_distinct_medium_labels_only(self):
        api = FakeAcademic()
        report = self.run_six(api)
        self.assertEqual(len(api.submissions), 30)
        self.assertEqual(api.peak, 5)
        self.assertEqual(report["accepted_labels"], 30)
        self.assertEqual(report["native_returns_reported"], 30)
        self.assertTrue(report["native_return_count_complete"])
        self.assertTrue(report["labels_started"])
        self.assertFalse(report["full_S2_dataset_accepted"])
        self.assertEqual(len({r["parent_id"] for r in report["cells"]}), 30)
        for number in range(1, 7):
            out = medium.folder(number)
            self.assertEqual(medium.read(out / "collection.json")["planned"], 5)
            self.assertEqual(len(medium.read(out / "submissions.json")), 5)
        for i, argv in enumerate(api.submissions):
            deps = [arg for arg in argv if arg.startswith("--dependency")]
            self.assertEqual(
                deps, [] if i % 5 == 0 else [f"--dependency=afterany:{100 + i}"]
            )

    def test_each_command_has_the_expected_five_parents(self):
        flattened = [name for number in range(1, 7) for name in medium.aliases(number)]
        self.assertEqual(flattened, [f"M{i}" for i in range(30)])
        for number in (0, 7, True):
            with self.assertRaisesRegex(ValueError, "batch1"):
                medium.aliases(number)

    def test_later_batch_waits_and_failure_cannot_be_treated_as_completion(self):
        self.assertFalse(medium.previous_finished(2))
        medium.folder(1).mkdir()
        medium.write(medium.folder(1) / "driver-status.json", {"driver_exit_code": 1})
        with self.assertRaisesRegex(ValueError, "Previous controller failed"):
            medium.previous_finished(2)

    def test_five_project_and_ten_shared_slots_count_pending_and_known_ids(self):
        other = "\n".join(f"{i}|PENDING|mvp3-P0" for i in range(1, 6))
        self.assertEqual(medium.slots(other), 5)
        self.assertEqual(medium.slots(other, {"10", "11", "12", "13"}), 1)
        self.assertEqual(medium.slots(other, {"10", "11", "12", "13", "14"}), 0)
        with self.assertRaisesRegex(ValueError, "Unreadable"):
            medium.slots("corrupt queue")

    def test_gurobi_retry_follows_all_thirty_primaries_and_preserves_failure(self):
        api = FakeAcademic(failure="once")
        report = self.run_six(api)
        self.assertEqual(len(api.submissions), 31)
        self.assertIn("retry-batch", api.submissions[-1][-1])
        self.assertEqual(report["processed_primary_cells"], 30)
        self.assertEqual(report["retry_attempts_collected"], 1)
        self.assertEqual(report["accepted_labels"], 30)
        self.assertFalse(report["native_return_count_complete"])
        self.assertEqual(len(report["attempts"]), 31)
        failed = [r for r in report["attempts"] if not r["accepted"]]
        self.assertEqual(len(failed), 1)
        self.assertTrue(Path(failed[0]["collection_file"]).exists())

    def test_second_gurobi_failure_never_loops_or_blocks_other_parents(self):
        api = FakeAcademic(failure="twice")
        report = self.run_six(api)
        self.assertEqual(len(api.submissions), 31)
        self.assertEqual(report["accepted_labels"], 29)
        self.assertEqual(report["status"], "finished_with_unavailable_labels")
        self.assertEqual(len(report["problems"]), 1)

    def test_other_failure_does_not_trigger_an_extra_solve(self):
        api = FakeAcademic(failure="audit")
        report = self.run_six(api)
        self.assertEqual(len(api.submissions), 30)
        self.assertEqual(report["accepted_labels"], 29)
        self.assertEqual(report["retry_attempts_collected"], 0)

    def test_unknown_submission_stops_without_replay_or_second_job(self):
        output = medium.folder(1)
        output.mkdir()
        api = FakeAcademic(ambiguous=True)
        with self.assertRaisesRegex(ValueError, "Unknown submission"):
            medium.execute(api, output, medium.aliases(1), wait=lambda _: None)
        self.assertEqual(len(api.submissions), 1)
        cell = output / "parents/M0/M0-incumbent"
        self.assertTrue((cell / "submission-intent.json").exists())
        self.assertFalse((cell / "submission.json").exists())

    def test_root_controller_failure_prevents_label_submission(self):
        medium.folder(1).mkdir()
        path = self.roots / "batch-06-M25-M29/driver-status.json"
        path.write_text('{"driver_exit_code": 1}')
        api = FakeAcademic()
        with self.assertRaisesRegex(ValueError, "Root controller failed"):
            medium.work(api, 1)
        self.assertEqual(api.submissions, [])

    def test_incomplete_roots_are_not_treated_as_thirty_matched_features(self):
        path = self.roots / "medium-progress.json"
        data = medium.read(path)
        data["accepted_roots"] = 29
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "thirty accepted"):
            medium.root_rows()

    def test_root_label_model_mismatch_is_never_accepted(self):
        batch = medium.folder(1) / "parents/M0"
        batch.mkdir(parents=True)
        medium.write(
            batch / "collection.json",
            {
                "source_commit": medium.SOURCE,
                "cells": [
                    {
                        "parent_id": "CFL_medium_instance_0",
                        "cell": "M0-incumbent",
                        "stage": "incumbent",
                        "accepted": True,
                        "model_identity": {"wrong": True},
                    }
                ],
            },
        )
        with self.assertRaisesRegex(ValueError, "model mismatch"):
            medium.publish()

    def test_first_label_controller_waits_for_root_closure(self):
        medium.folder(1).mkdir()
        with patch.object(
            medium, "roots_finished", side_effect=[False, True]
        ) as finished:
            api = FakeAcademic()
            medium.work(api, 1, wait=lambda _: None)
        self.assertEqual(finished.call_count, 2)
        self.assertEqual(len(api.submissions), 5)


if __name__ == "__main__":
    unittest.main()
