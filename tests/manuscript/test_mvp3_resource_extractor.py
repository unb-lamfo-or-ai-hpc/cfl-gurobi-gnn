"""Offline parsing checks for phase-resource reporting."""

import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
api = runpy.run_path(str(ROOT / "scripts/manuscript/extraer_informe66_v3.py"))


class ResourceExtractorTests(unittest.TestCase):
    def test_declared_threads_and_allocated_processors_are_separate(self):
        parsed = api["parse_solver_lines"](
            [
                "Thread count: 32 physical cores, 64 logical processors, using up to 32 threads",
                "Thread count was 16 (of 64 available processors)",
            ]
        )
        self.assertEqual(parsed["thread_headers"][0]["maximum_threads_declared"], 32)
        self.assertEqual(parsed["thread_headers"][0]["logical_processors"], 64)
        self.assertEqual(parsed["thread_summaries"][0]["threads_reported"], 16)

    def test_empty_parent_accounting_does_not_hide_step_memory(self):
        records = api["accounting_rows"](
            "123||\n123.batch|9048K|\n123.0|6437912K|\n", ["JobIDRaw", "MaxRSS"]
        )
        measured = [
            (api["rss_kib"](r["MaxRSS"]), r["JobIDRaw"]) for r in records if r["MaxRSS"]
        ]
        self.assertEqual(max(measured), (6437912, "123.0"))

    def test_missing_or_requested_memory_is_not_usage(self):
        parsed = api["parse_solver_lines"](["#SBATCH --mem=192G", "Threads 0"])
        self.assertEqual(parsed["memory_log_observations"], [])
        self.assertEqual(parsed["thread_headers"], [])
        self.assertIsNone(api["rss_kib"](""))

    def test_malformed_accounting_is_rejected(self):
        with self.assertRaises(ValueError):
            api["accounting_rows"]("invalid|42|\n", ["JobIDRaw", "MaxRSS"])


if __name__ == "__main__":
    unittest.main()
