"""Guard content restoration and current numerical scope without native execution."""

import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "manuscript/mvp3"
base = (ROOT / "manuscript/index.qmd").read_text(encoding="utf-8")
current = (DATA / "index.qmd").read_text(encoding="utf-8")
prefix = current.split("# Methodology\n", 1)[0]
intro = current.split("# Related Work\n", 1)[0]
assert hashlib.sha256(intro.encode()).hexdigest() == "c2bc41e8689030691651c5fed9fe27837bf5f60f927b5051e07845013d65b48e"
assert (
    hashlib.sha256(prefix.encode()).hexdigest() in {
        "1af9f9d3460908b6cf870b332323bb0955b2869d7584c0eabf644b3a8e74b85d",
        "7938ab3ae50de6c5c0ceb100ac07feeb7567fea6f3c6bd07183c7f590939d676",
        "1c3e050746960def1ee4b3d1ef333b9d638fdab59d233dd73d9eff9944c2681c",
    }
)
for kind in ("fig", "tbl"):
    expected = set(re.findall(r"\{#" + kind + r"-([^ }]+)", base))
    actual = set(re.findall(r"\{#" + kind + r"-([^ }]+)", current))
    assert expected <= actual, (kind, expected - actual)
assert not re.search(r"^#+ Appendix [A-Z]", current, re.MULTILINE)
mapping = [
    ("gnn-methods-audit.md", "appendix-A.md"),
    ("gnn-mathematical-foundations.md", "appendix-A8.md"),
    ("extended-results.md", "appendix-B.md"),
    ("configuration-reference.md", "appendix-C.md"),
]
for original, restored in mapping:
    source = (ROOT / "manuscript/supplement" / original).read_text(encoding="utf-8")
    target = (DATA / restored).read_text(encoding="utf-8")
    for label in re.findall(r"\{#((?:fig|tbl)-[^ }]+)", source):
        assert "{#" + label in target, label
    for include in re.findall(r"\{\{< include (.+?) >\}\}", source):
        assert "{{< include " + include + " >}}" in target, include
    for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", source):
        assert "](" + image + ")" in target, image
assert (DATA / "appendix-A8.md").read_text(encoding="utf-8") == (
    ROOT / "manuscript/supplement/gnn-mathematical-foundations.md"
).read_text(encoding="utf-8")
appendices = (DATA / "appendices.qmd").read_text(encoding="utf-8")
assert all(
    "{{< include " + name + " >}}" in appendices
    for name in [
        "appendix-A.md",
        "appendix-A8.md",
        "appendix-A9.md",
        "appendix-B.md",
        "appendix-B14.md",
        "appendix-C.md",
        "appendix-C12.md",
    ]
)
assert "990 solves" not in (DATA / "appendix-C.md").read_text(encoding="utf-8")
snapshot = json.loads((DATA / "snapshot.json").read_bytes())
assert (
    snapshot["usable_total_terminal_labels"] == 43
    and snapshot["usable_medium_terminal_labels"] == 13
)
assert snapshot["M9"]["threads_header"] == snapshot["M9"]["threads_terminal"] == 32
assert (
    snapshot["M9"]["parameters"]["IntegralityFocus"] == 1
    and snapshot["M9"]["parameters"]["TimeLimit"] == 43200
)
times = snapshot["M9"]["target_times"]["times"]
ordered = [times[k]["seconds"] for k in ["0.1", "0.05", "0.01", "0.0001"]]
assert ordered == sorted(ordered) and ordered[-1] <= snapshot["M9"]["native_seconds"]
assert snapshot["full_S2_dataset_accepted"] is False
with (DATA / "instances66.csv").open(encoding="utf-8", newline="") as stream:
    instances = list(csv.DictReader(stream))
assert len(instances) == 66
assert (
    next(r for r in instances if r["instance"] == "M9")["final_audit"] == "unqualified"
)
assert "38540.73" in (DATA / "appendix-B14.md").read_text(encoding="utf-8")
assert "MaxRSS" in (DATA / "appendix-C12.md").read_text(encoding="utf-8")
with (DATA / "resources-by-phase.csv").open(encoding="utf-8", newline="") as stream:
    resources = list(csv.DictReader(stream))
assert len(resources) == snapshot["resource_records_received"] == 110
assert len({(r["job_id"], r["phase"]) for r in resources}) == 110
assert all(r["threads_header_max"] == r["threads_terminal"] == "32" for r in resources)
assert sum(r["attempt"] == "primary" for r in resources) == 109
supplement = next(r for r in resources if r["attempt"] == "supplementary")
assert supplement["instance"] == "M9"
assert abs(float(supplement["worker_MaxRSS_GiB"]) - 62.24079513549805) < 1e-12
assert all("sampled" in r["memory_scope"] for r in resources)
print(
    "MVP3_RESTORATION_OK: protected text, original exhibits, full A/B/C, 66 parents, M9 supplement and phase-resource definitions"
)
