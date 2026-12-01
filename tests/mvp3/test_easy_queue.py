"""Scheduling doubles only: five queued, one serial CFL lane, preserved retries."""

import importlib.util
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/mvp3/continue_easy_queue.py"
spec = importlib.util.spec_from_file_location("easy_queue", SCRIPT)
window = importlib.util.module_from_spec(spec)
spec.loader.exec_module(window)


class FakeAcademic:
    ACK = "invented-author-release"

    def __init__(self, *, failure=None, ambiguous=False):
        self.failure, self.ambiguous = failure, ambiguous
        self.submissions, self.live, self.batches = [], {}, {}
        self.peak = 0

    def digest(self, plan):
        return "invented-digest"

    def prepare(self, batch, aliases, stage, source, **kwargs):
        batch.mkdir(parents=True)
        cell = aliases[0] + "-incumbent"
        (batch / cell).mkdir()
        script = batch / cell / "job.sbs"
        script.write_text("invented script; never executed")
        self.batches[str(script)] = (batch, aliases[0], cell)
        return {"cells": [{"name": cell, "script": str(script)}]}

    def client(self, argv, folder, label, environment):
        if argv[0] == "squeue":
            return "1|RUNNING|mvp3-P0\n" + "\n".join(
                job + "|PENDING|s2-" + item[2] for job, item in self.live.items()
            )
        if argv[0] == "sbatch":
            self.submissions.append(argv)
            if self.ambiguous:
                return "unknown outcome"
            job = str(100 + len(self.submissions))
            self.live[job] = self.batches[argv[-1]]
            self.peak = max(self.peak, len(self.live))
            return job + ";ufrn"
        job = argv[4]
        return job + "|COMPLETED"

    def accounting(self, raw, job):
        batch, alias, cell = self.live.pop(job)
        failed = (
            alias == "E22"
            and self.failure
            and (batch.name.endswith("try0") or self.failure == "twice")
        )
        if failed:
            error = batch / cell / "attempt"
            error.mkdir()
            window.write(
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
        row = {
            "cell": cell,
            "parent_id": "CFL_easy_instance_" + cell.split("-")[0][1:],
            "stage": "incumbent",
            "accepted": observed[cell]["state"] == "COMPLETED",
            "scheduler": observed[cell],
            "model_identity": {"test": cell.split("-")[0]},
        }
        row["disposition"] = (
            "accepted_label" if row["accepted"] else "missing_or_worker_failure"
        )
        if row["accepted"]:
            row["native_returns"] = 1
        return {"source_commit": window.SOURCE, "cells": [row]}


class EasyQueueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.campaign = self.root / "campaign"
        self.output = self.campaign / "operator"
        self.output.mkdir(parents=True)
        scope = ExitStack()
        self.addCleanup(scope.close)
        scope.enter_context(patch("builtins.print"))
        for name, value in (
            ("CAMPAIGN", self.campaign),
            ("OUTPUT", self.output),
            ("RUN", self.root),
        ):
            scope.enter_context(patch.object(window, name, value))
        scope.enter_context(
            patch.object(window.os, "getuid", return_value=7, create=True)
        )
        self.retained = []
        for i in range(30):
            for stage in ("root_relaxation", "incumbent"):
                if stage == "incumbent" and i >= 22:
                    continue
                self.retained.append(
                    {
                        "cell": f"E{i}-{stage}",
                        "parent_id": f"CFL_easy_instance_{i}",
                        "stage": stage,
                        "accepted": True,
                        "disposition": "accepted",
                        "native_returns": 1,
                        "model_identity": {"test": f"E{i}"},
                    }
                )

    def test_five_queued_and_serial_dependencies_across_poll_cycles(self):
        api = FakeAcademic()
        result = window.dispatch(api, self.retained, wait=lambda _: None)
        self.assertEqual(api.peak, 5)
        self.assertEqual(len(api.submissions), 8)
        self.assertEqual(api.submissions[0][:2], ["sbatch", "--parsable"])
        for i, argv in enumerate(api.submissions[1:], 1):
            self.assertIn("--dependency=afterany:" + str(100 + i), argv)
            self.assertFalse(any("afterok" in arg for arg in argv))
        self.assertEqual(result["accepted_easy_labels"], 30)
        self.assertEqual(result["native_returns_reported"], 60)
        self.assertTrue(result["native_return_count_complete"])
        self.assertEqual(result["retry_attempts_collected"], 0)

    def test_gurobi_error_retry_is_new_attempt_after_other_primaries(self):
        api = FakeAcademic(failure="once")
        result = window.dispatch(api, self.retained, wait=lambda _: None)
        self.assertEqual(len(api.submissions), 9)
        self.assertIn("E29-try0", api.submissions[-2][-1])
        self.assertIn("E22-try1", api.submissions[-1][-1])
        self.assertTrue((self.output / "attempts/E22-try0/collection.json").exists())
        self.assertTrue((self.output / "attempts/E22-try1/collection.json").exists())
        self.assertFalse(result["attempts"][0]["accepted"])
        self.assertEqual(result["accepted_easy_labels"], 30)
        self.assertFalse(result["native_return_count_complete"])
        self.assertEqual(result["retry_attempts_collected"], 1)
        self.assertEqual(result["problems"], [])

    def test_second_gurobi_failure_does_not_loop_or_stop_other_cells(self):
        api = FakeAcademic(failure="twice")
        result = window.dispatch(api, self.retained, wait=lambda _: None)
        self.assertEqual(len(api.submissions), 9)
        self.assertEqual(result["accepted_easy_labels"], 29)
        self.assertEqual(result["status"], "finished_with_failures")
        self.assertEqual(len(result["problems"]), 1)

    def test_other_error_is_retained_without_retry_or_launch_freeze(self):
        api = FakeAcademic(failure="audit")
        result = window.dispatch(api, self.retained, wait=lambda _: None)
        self.assertEqual(len(api.submissions), 8)
        self.assertEqual(result["accepted_easy_labels"], 29)
        self.assertEqual(result["retry_attempts_collected"], 0)

    def test_uncertain_scheduler_response_is_never_replayed(self):
        api = FakeAcademic(ambiguous=True)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            window.dispatch(api, self.retained, wait=lambda _: None)
        self.assertEqual(len(api.submissions), 1)
        self.assertTrue(
            (
                self.output / "attempts/E22-try0/E22-incumbent/submission-intent.json"
            ).exists()
        )
        self.assertFalse(
            (self.output / "attempts/E22-try0/E22-incumbent/submission.json").exists()
        )

    def test_shared_ten_and_project_five_include_invisible_known_ids(self):
        other = "\n".join(f"{i}|PENDING|mvp3-P0" for i in range(1, 10))
        self.assertEqual(window.available_slots(other, {}), 1)
        self.assertEqual(window.available_slots(other, {"20"}), 0)
        self.assertEqual(window.available_slots("", {str(i) for i in range(5)}), 0)
        with self.assertRaisesRegex(ValueError, "Unreadable"):
            window.available_slots("broken", {})

    def test_changed_model_cannot_become_accepted_label(self):
        bad = {
            "cell": "E22-incumbent",
            "parent_id": "CFL_easy_instance_22",
            "stage": "incumbent",
            "accepted": True,
            "model_identity": {"wrong": True},
            "disposition": "accepted_label",
            "retry_ordinal": 0,
        }
        with self.assertRaisesRegex(ValueError, "model mismatch"):
            window.progress(self.retained, [bad])

    def test_wrong_old_process_is_never_signalled(self):
        (self.campaign / "controller.pid").write_text("99")
        with (
            patch.object(
                window,
                "process",
                return_value=(["bash", "other-project", "--worker"], "S"),
            ),
            patch.object(window.os, "kill") as kill,
        ):
            with self.assertRaisesRegex(ValueError, "Wrong old"):
                window.quiesce_previous()
            kill.assert_not_called()

    @unittest.skipUnless(hasattr(window.signal, "SIGSTOP"), "POSIX service handover")
    def test_failed_old_pair_restores_shell_without_new_submission(self):
        (self.campaign / "controller.pid").write_text("99")
        batch = self.campaign / "incumbent-E20-E21"
        batch.mkdir()
        old = ["bash", str(self.campaign / "command.sh"), "--worker"]
        child = [
            str(window.PYTHON),
            "-I",
            "-B",
            str(self.root / "source/scripts/mvp3/collect_s2.py"),
            "run",
            str(batch),
        ]
        state = {"shell": "S"}

        def process(pid):
            return (old, state["shell"]) if pid == 99 else (child, "Z")

        def kill(pid, sig):
            self.assertEqual(pid, 99)
            self.assertNotEqual(sig, window.signal.SIGTERM)
            state["shell"] = "T" if sig == window.signal.SIGSTOP else "S"

        with (
            patch.object(window, "process", side_effect=process),
            patch.object(window, "children", return_value=["100"]),
            patch.object(window.os, "kill", side_effect=kill),
            self.assertRaisesRegex(ValueError, "no collection"),
        ):
            window.quiesce_previous()
        self.assertEqual(state["shell"], "S")

    @unittest.skipUnless(hasattr(window.signal, "SIGSTOP"), "POSIX service handover")
    def test_handover_retires_only_shell_after_existing_pair_is_collected(self):
        (self.campaign / "controller.pid").write_text("99")
        batch = self.campaign / "incumbent-E20-E21"
        batch.mkdir()
        window.write(batch / "collection.json", {})
        state = {"shell": "S", "terminated": False}
        old = ["bash", str(self.campaign / "command.sh"), "--worker"]
        child = [
            str(window.PYTHON),
            "-I",
            "-B",
            str(self.root / "source/scripts/mvp3/collect_s2.py"),
            "run",
            str(batch),
        ]

        def process(pid):
            return (old, state["shell"]) if pid == 99 else (child, "Z")

        def kill(pid, sig):
            self.assertEqual(pid, 99)
            if sig == window.signal.SIGSTOP:
                state["shell"] = "T"
            elif sig == window.signal.SIGTERM:
                state["terminated"] = True
            else:
                state["shell"] = "gone" if state["terminated"] else "S"

        with (
            patch.object(window, "process", side_effect=process),
            patch.object(window, "children", return_value=["100"]),
            patch.object(window.os, "kill", side_effect=kill),
        ):
            window.quiesce_previous()
        self.assertTrue(
            json.loads((self.output / "handover.json").read_text())[
                "only_service_shell_retired"
            ]
        )


if __name__ == "__main__":
    unittest.main()
