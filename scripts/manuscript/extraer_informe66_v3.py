"""Resumen de evidencias existentes. Biblioteca estándar, sin Gurobi ni Slurm."""

import csv
import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

RUN = Path("/home/vrrcelestino/cfl-gurobi-gnn-mvp30/runs/s2-academic-faa99d433e70")
SOURCE = "faa99d433e70b03b00c961345a6f07ca81f60686"
TARGETS = (0.1, 0.05, 0.01, 0.0001)


def load(path):
    return json.loads(Path(path).read_bytes())


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def vector_counts(values):
    counts = Counter(
        total=0,
        zero=0,
        le_half=0,
        ge_half=0,
        eq_half=0,
        near_zero_1e6=0,
        positive_le_half=0,
        gt_half=0,
        negative=0,
    )
    for value in values:
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("Vector no finito")
        counts["total"] += 1
        counts["zero"] += value == 0
        counts["le_half"] += value <= 0.5
        counts["positive_le_half"] += 0 < value <= 0.5
        counts["gt_half"] += value > 0.5
        counts["negative"] += value < 0
        counts["ge_half"] += value >= 0.5
        counts["eq_half"] += value == 0.5
        counts["near_zero_1e6"] += abs(value) <= 1e-6
    assert counts["le_half"] + counts["ge_half"] == counts["total"] + counts["eq_half"]
    assert (
        sum(counts[k] for k in ("zero", "positive_le_half", "gt_half", "negative"))
        == counts["total"]
    )
    return dict(counts)


def gap(primal, dual):
    if (
        primal is None
        or dual is None
        or not all(math.isfinite(x) and abs(x) < 1e100 for x in (primal, dual))
    ):
        return None
    if primal == 0:
        return 0.0 if dual == 0 else None
    return abs(primal - dual) / abs(primal)


def target_times(attempt):
    found = {str(t): None for t in TARGETS}
    prior, ordinal = "0" * 64, 0
    digest = hashlib.sha256()
    truncated = False
    path = attempt / "native-events.jsonl"
    if not path.exists():
        return {"times": found, "missing_reason": "eventos_no_disponibles"}
    with path.open("rb") as stream:
        for raw in stream:
            digest.update(raw)
            if not raw.endswith(b"\n"):
                truncated = True
                break
            frame = json.loads(raw)
            checksum = frame.pop("frame_sha256")
            ordinal += 1
            if (
                frame["previous_sha256"] != prior
                or frame["ordinal"] != ordinal
                or hashlib.sha256(canonical(frame)).hexdigest() != checksum
            ):
                raise ValueError("Cadena de eventos no válida")
            prior = checksum
            event = frame["payload"]
            if event.get("kind") != "native_callback":
                continue
            primal = event.get("OBJBST", {}).get("value")
            dual = event.get("OBJBND", {}).get("value")
            runtime = event.get("native_runtime", {}).get("value")
            current = gap(primal, dual)
            if (
                current is None
                or runtime is None
                or not math.isfinite(runtime)
                or runtime < 0
            ):
                continue
            for target in TARGETS:
                if current <= target and found[str(target)] is None:
                    found[str(target)] = {
                        "seconds": runtime,
                        "observed_gap": current,
                        "callback_ordinal": event.get("callback_ordinal"),
                        "clock": "native_runtime",
                        "origin": "native_callback",
                        "intermediate_incumbent_audit": "no_recalculada_en_esta_extraccion",
                    }
    terminal = attempt / "worker-terminal.json"
    if terminal.exists() and not truncated:
        expected = load(terminal)
        if (
            expected["journal_sha256"] != digest.hexdigest()
            or expected["last_frame_sha256"] != prior
        ):
            raise ValueError("Eventos no coinciden con el cierre del worker")
    return {
        "times": found,
        "complete_frames": ordinal,
        "truncated_tail": truncated,
        "journal_sha256": digest.hexdigest(),
        "interpretation": "primer_cruce_observado_por_callback_no_tiempo_continuo_exacto",
    }


"""Read retained CFL logs and optional Slurm accounting; never run a solver."""
import argparse
import re
import subprocess


def parse_solver_lines(lines):
    headers, summaries, memory = [], [], []
    header_re = re.compile(
        r"Thread count:\s*(\d+) physical cores?,\s*(\d+) logical processors?,\s*using up to (\d+) threads?"
    )
    summary_re = re.compile(
        r"Thread count was (\d+)\s*\(of (\d+) (?:available\s+)?processors?(?:\s+available)?\)"
    )
    for number, line in enumerate(lines, 1):
        match = header_re.search(line)
        if match:
            headers.append(
                {
                    "line": number,
                    "physical_cores": int(match[1]),
                    "logical_processors": int(match[2]),
                    "maximum_threads_declared": int(match[3]),
                    "raw": line.strip(),
                }
            )
        match = summary_re.search(line)
        if match:
            summaries.append(
                {
                    "line": number,
                    "threads_reported": int(match[1]),
                    "available_processors_reported": int(match[2]),
                    "raw": line.strip(),
                }
            )
        if re.search(
            r"memory\s+(?:used|usage)|(?:peak|maximum)\s+memory", line, re.IGNORECASE
        ) and re.search(
            r"\d+(?:\.\d+)?\s*(?:KB|MB|GB|TB|KiB|MiB|GiB|TiB)", line, re.IGNORECASE
        ):
            memory.append({"line": number, "raw": line.strip()})
    return {
        "thread_headers": headers,
        "thread_summaries": summaries,
        "memory_log_observations": memory,
    }


def read_solver_log(path):
    checksum = hashlib.sha256()

    def lines():
        with path.open("rb") as stream:
            for raw in stream:
                checksum.update(raw)
                yield raw.decode("utf-8", errors="replace")

    data = parse_solver_lines(lines())
    return dict(path=str(path), sha256_at_read=checksum.hexdigest(), **data)


def accounting_rows(text, fields):
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        values = line.split("|")
        if len(values) == len(fields) + 1 and not values[-1]:
            values.pop()
        if len(values) != len(fields):
            raise ValueError("Unexpected sacct column count")
        row = dict(zip(fields, values))
        if not re.fullmatch(r"\d+(?:\.[A-Za-z0-9_-]+)?", row["JobIDRaw"]):
            raise ValueError("Unexpected job/step identifier")
        rows.append(row)
    return rows


def rss_kib(value):
    if not value:
        return None
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([KMGT]?)", value)
    if not match:
        return None
    # sacct is explicitly requested in K; preserve its raw cell beside this conversion.
    return (
        float(match[1])
        * {"": 1, "K": 1, "M": 1024, "G": 1024**2, "T": 1024**3}[match[2]]
    )


def enrich_resources(report, output, query_accounting=False):
    records, seen, errors = [], set(), []
    known_times = {}
    candidates = []
    for record in report["instances"]:
        for key in ("root_evidence", "label_evidence"):
            if record.get(key):
                candidates.append(record[key])
        label = record.get("label_evidence")
        if label and record.get("target_times"):
            attempt = Path(label["collection_file"]).parent / label["cell"] / "attempt"
            known_times[str(attempt)] = record["target_times"]
    # Retain all attempts, including rejected/retried primary cells.
    for historical in report.get("attempt_history", []):
        path = Path(historical["collection"])
        try:
            for cell in load(path).get("cells", []):
                candidates.append({**cell, "collection_file": str(path)})
        except (OSError, ValueError, KeyError) as error:
            errors.append({"file": str(path), "error": type(error).__name__})
    base = RUN.parent.parent
    # Separate supplementary outcomes; never substitute them into primary timing rows.
    for pattern in (
        "s2-M9-supplement-*/*/collection.json",
        "s2-capture-repair-*/*/collection.json",
    ):
        for path in sorted((base / "runs").glob(pattern)):
            supplementary = load(path)
            report.setdefault("supplementary_collections", []).append(
                {
                    "collection_file": str(path),
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "report": supplementary,
                }
            )
            for cell in supplementary.get("cells", []):
                candidates.append(
                    {
                        **cell,
                        "collection_file": str(path),
                        "supplementary_attempt": True,
                    }
                )
    for cell in candidates:
        path = Path(cell["collection_file"])
        scheduler = cell.get("scheduler") or {}
        job = str(scheduler.get("job_id") or "")
        if cell.get("attempt_directory"):
            attempt = Path(cell["attempt_directory"])
        elif cell.get("supplementary_attempt"):
            alias = cell["cell"].split("-")[0]
            attempt = path.parent / alias / "attempt"
        else:
            attempt = path.parent / cell["cell"] / "attempt"
        identity = (str(attempt), job)
        if identity in seen:
            continue
        seen.add(identity)
        folder = attempt.parent
        if not attempt.resolve().is_relative_to((base / "runs").resolve()):
            errors.append({"file": str(attempt), "error": "outside_dedicated_CFL_runs"})
            continue
        native_path = attempt / "native-result.json"
        native = load(native_path) if native_path.is_file() else {}
        log_paths = (
            sorted(folder.glob(f"slurm-{job}.out")) if re.fullmatch(r"\d+", job) else []
        )
        logs = [read_solver_log(log) for log in log_paths]
        native_values = native.get("native") or {}
        parameters = native.get("parameters") or {}
        stage = cell.get("stage") or (
            "incumbent" if "incumbent" in cell.get("cell", "") else None
        )
        row = {
            "cell": cell.get("cell"),
            "parent_id": cell.get("parent_id"),
            "phase": stage,
            "supplementary": bool(cell.get("supplementary_attempt")),
            "original_accepted": cell.get("accepted"),
            "attempt_directory": str(attempt),
            "job_id": job or None,
            "scheduler_at_collection": scheduler,
            "native_result_sha256": hashlib.sha256(native_path.read_bytes()).hexdigest()
            if native_path.is_file()
            else None,
            "native_runtime_seconds": (native_values.get("native_runtime") or {}).get(
                "value"
            ),
            "optimize_external_wall_seconds": native_values.get(
                "optimize_external_wall_seconds"
            ),
            "native_work": native_values.get("native_Work"),
            "parameter_inventory": parameters,
            "gurobi_memory_attributes": {
                name: native_values.get(name) for name in ("MemUsed", "MaxMemUsed")
            },
            "solver_logs": logs,
            "log_missing_reason": None if logs else "retained_slurm_stdout_not_found",
            "memory_scope": "Slurm MaxRSS is maximum sampled resident memory of a task within its step, not requested memory; do not sum step peaks",
            "phase_scope": "one preparation/optimisation call; job peak cannot be apportioned to load, solve and audit without separate measurements",
        }
        if stage == "incumbent":
            try:
                row["target_times"] = (
                    known_times[str(attempt)]
                    if str(attempt) in known_times
                    else target_times(attempt)
                )
            except (OSError, ValueError, KeyError) as error:
                row["target_times_missing"] = type(error).__name__
        records.append(row)
    jobs = sorted(
        {
            r["job_id"]
            for r in records
            if r["job_id"] and re.fullmatch(r"\d+", r["job_id"])
        },
        key=int,
    )
    fields = [
        "JobIDRaw",
        "JobName",
        "State",
        "ElapsedRaw",
        "AllocCPUS",
        "ReqCPUS",
        "ReqMem",
        "MaxRSS",
        "MaxRSSTask",
        "MaxVMSize",
        "AveRSS",
        "TotalCPU",
        "UserCPU",
        "SystemCPU",
        "NodeList",
        "Partition",
        "Timelimit",
        "AllocTRES",
    ]
    all_steps = []
    if query_accounting and jobs:
        # Explicit, read-only command on IDs found in CFL receipts only.
        argv = [
            "sacct",
            "--noheader",
            "--parsable2",
            "--units=K",
            "--jobs",
            ",".join(jobs),
            "--format=" + ",".join(fields),
        ]
        result = subprocess.run(
            argv, capture_output=True, text=True, timeout=60, check=False
        )
        (output / "resources-sacct.stdout.txt").write_text(
            result.stdout, encoding="utf-8"
        )
        (output / "resources-sacct.stderr.txt").write_text(
            result.stderr, encoding="utf-8"
        )
        report["accounting_query"] = {
            "argv": argv,
            "returncode": result.returncode,
            "queried_utc": datetime.now(timezone.utc).isoformat(),
        }
        if result.returncode == 0:
            all_steps = accounting_rows(result.stdout, fields)
        else:
            errors.append({"error": "sacct_nonzero", "returncode": result.returncode})
    for row in records:
        steps = [s for s in all_steps if s["JobIDRaw"].split(".")[0] == row["job_id"]]
        row["slurm_steps"] = steps
        measured = [
            (rss_kib(s["MaxRSS"]), s["JobIDRaw"])
            for s in steps
            if rss_kib(s["MaxRSS"]) is not None
        ]
        peak = max(measured, default=(None, None))
        row["largest_step_task_MaxRSS_KiB"] = peak[0]
        row["largest_step_task_MaxRSS_step"] = peak[1]
        row["largest_step_task_MaxRSS_GiB"] = (
            peak[0] / 1024**2 if peak[0] is not None else None
        )
        row["memory_missing_reason"] = (
            None
            if measured
            else (
                "sacct_has_no_MaxRSS_for_retained_steps"
                if query_accounting
                else "accounting_query_not_requested"
            )
        )
        if steps:
            master = next((s for s in steps if s["JobIDRaw"] == row["job_id"]), None)
            row["job_elapsed_seconds"] = (
                int(master["ElapsedRaw"])
                if master and master["ElapsedRaw"].isdigit()
                else None
            )
    report["resource_records"] = records
    report["resource_errors"] = errors
    report["resource_definitions"] = {
        "native_seconds": "Gurobi Runtime since optimize entry",
        "callback_seconds": "first observed gap crossing; retain original threshold fractions",
        "job_seconds": "Slurm elapsed including process startup and postsolve work",
        "threads": "actual printed header maximum and terminal Thread count was reported separately; Threads=0 is a parameter",
        "memory": "MaxRSS per step/task in K, converted to GiB; Gurobi GB attributes remain separate if recorded",
        "missing": "null denotes unavailable, never zero; running attempts are incomplete",
        "future_phases": "graph construction, serial/DDP training, inference, Start construction and B/R/G optimisation require their own phase records; no results invented",
    }
    report["solver_imported"] = False
    report["native_calls"] = report["jobs_submitted"] = 0
    with (output / "resources-by-phase.csv").open(
        "x", encoding="utf-8-sig", newline=""
    ) as stream:
        fields_out = [
            "cell",
            "phase",
            "supplementary",
            "job_id",
            "native_runtime_seconds",
            "optimize_external_wall_seconds",
            "job_elapsed_seconds",
            "largest_step_task_MaxRSS_GiB",
            "largest_step_task_MaxRSS_step",
            "memory_missing_reason",
            "threads_header_max",
            "threads_terminal_reported",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields_out)
        writer.writeheader()
        for row in records:
            flat = {k: row.get(k) for k in fields_out}
            flat["threads_header_max"] = ",".join(
                str(h["maximum_threads_declared"])
                for log in row["solver_logs"]
                for h in log["thread_headers"]
            )
            flat["threads_terminal_reported"] = ",".join(
                str(h["threads_reported"])
                for log in row["solver_logs"]
                for h in log["thread_summaries"]
            )
            writer.writerow(flat)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--accounting", action="store_true", help="Read sacct for CFL receipt IDs only"
    )
    args = parser.parse_args()
    parents = load(RUN / "source/configs/mvp3/v1/parent-manifest.json")["parents"]
    selected, history = {}, []
    errors = []
    for path in sorted(RUN.rglob("collection.json")):
        if not (path.parent / "plan.json").is_file():
            continue
        try:
            report = load(path)
            if report.get("source_commit") != SOURCE:
                continue
            for original in report["cells"]:
                if original.get("stage") not in ("root_relaxation", "incumbent"):
                    continue
                row = {**original, "collection_file": str(path)}
                key = row["parent_id"], row["stage"]
                history.append(
                    {
                        "parent_id": key[0],
                        "stage": key[1],
                        "accepted": row["accepted"],
                        "collection": str(path),
                        "scheduler": row.get("scheduler"),
                    }
                )
                if key not in selected or (
                    not selected[key]["accepted"] and row["accepted"]
                ):
                    selected[key] = row
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AssertionError,
            OverflowError,
        ) as error:
            errors.append({"file": str(path), "error": type(error).__name__})
    result = []
    for parent in parents:
        identity = parent["original_id"]
        root, label = (
            selected.get((identity, "root_relaxation")),
            selected.get((identity, "incumbent")),
        )
        record = {
            "alias": parent["alias"],
            "parent_id": identity,
            "family": parent["family"],
            "role": parent["role"],
            "root_accepted": bool(root and root["accepted"]),
            "label_accepted": bool(label and label["accepted"]),
            "root_capture_seconds": None,
            "root_native_seconds": None,
            "label_native_seconds": None,
            "final_gap": None,
            "root_distribution": None,
            "target_times": None,
            "missing_reason_root": None if root else "sin_coleccion_terminal",
            "missing_reason_label": None if label else "sin_coleccion_terminal",
        }
        if root:
            record["root_evidence"] = root
            record["model_identity"] = root.get("model_identity")
            record["root_native_seconds"] = root.get("runtime", {}).get("value")
            point = root.get("root_point") or {}
            record["root_capture_seconds"] = point.get("native_runtime", {}).get(
                "value"
            )
            descriptor = point.get("root_vector")
            if descriptor and descriptor.get("sha256"):
                artifact = (
                    Path(root["collection_file"]).parent
                    / root["cell"]
                    / "attempt/artifacts"
                    / (descriptor["sha256"] + ".json")
                )
                try:
                    raw = artifact.read_bytes()
                    if hashlib.sha256(raw).hexdigest() != descriptor["sha256"]:
                        raise ValueError("Identidad del vector no válida")
                    values = json.loads(raw)
                    if (
                        len(values) != descriptor["count"]
                        or len(values) != root["model_identity"]["variables"]
                    ):
                        raise ValueError("Dimensión no válida")
                    record["root_distribution"] = vector_counts(values)
                    del values, raw
                except (
                    OSError,
                    ValueError,
                    KeyError,
                    TypeError,
                    AssertionError,
                    OverflowError,
                ) as error:
                    record["root_distribution_missing"] = type(error).__name__
        if label:
            record["label_evidence"] = label
            record["label_native_seconds"] = label.get("runtime", {}).get("value")
            record["final_gap"] = label.get("gap", {}).get("value")
            attempt = Path(label["collection_file"]).parent / label["cell"] / "attempt"
            try:
                record["target_times"] = target_times(attempt)
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                AssertionError,
                OverflowError,
            ) as error:
                record["target_times_missing"] = type(error).__name__
            record["root_label_identity_matches"] = bool(
                root and root.get("model_identity") == label.get("model_identity")
            )
        result.append(record)
    summary = []
    for family in ("easy", "medium", "hard"):
        rows = [r for r in result if r["family"] == family]
        available = [r for r in rows if r["root_distribution"]]
        totals = {
            k: sum(r["root_distribution"][k] for r in available)
            for k in (
                "total",
                "zero",
                "le_half",
                "ge_half",
                "eq_half",
                "near_zero_1e6",
                "positive_le_half",
                "gt_half",
                "negative",
            )
        }
        summary.append(
            {
                "family": family,
                "planned_parents": len(rows),
                "root_vectors_summarized": len(available),
                "label_collections": sum(
                    r["label_evidence"] is not None
                    for r in rows
                    if "label_evidence" in r
                ),
                "counts": totals,
                "percent_pooled": {
                    k: 100 * totals[k] / totals["total"] if totals["total"] else None
                    for k in totals
                    if k != "total"
                },
            }
        )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = RUN / "analysis" / ("informe66-" + stamp)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "schema_version": "mvp3-informe66-v3-resources",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": SOURCE,
        "snapshot_scope": "colecciones_terminales_disponibles_al_leer_cada_archivo",
        "solver_imported": False,
        "native_calls": 0,
        "jobs_submitted": 0,
        "thresholds_fraction": TARGETS,
        "percentage_definition": "todas_las_columnas_originales",
        "overlap_definition": "zero,positive_le_half,gt_half,negative son categorías disjuntas;no se redondean valores",
        "exact_zero_and_auxiliary_tolerance": "zero usa igualdad exacta;near_zero_1e6 es auxiliar",
        "instances": result,
        "class_statistics": summary,
        "attempt_history": history,
        "errors": errors,
    }
    enrich_resources(report, output, args.accounting)
    with (output / "informe66.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
    with (output / "instancias66.csv").open(
        "x", encoding="utf-8-sig", newline=""
    ) as stream:
        columns = [
            "alias",
            "family",
            "role",
            "root_accepted",
            "label_accepted",
            "root_capture_seconds",
            "root_native_seconds",
            "label_native_seconds",
            "final_gap",
            "t_10pct",
            "t_5pct",
            "t_1pct",
            "t_001pct",
            "rows",
            "columns",
            "nonzeros",
            "pct_zero",
            "pct_positive_le_half",
            "pct_gt_half",
            "pct_negative",
            "pct_le_half",
            "pct_ge_half",
        ]
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for record in result:
            row = {k: record.get(k) for k in columns}
            model = record.get("model_identity") or {}
            row.update(
                rows=model.get("rows"),
                columns=model.get("variables"),
                nonzeros=model.get("nonzeros"),
            )
            counts = record.get("root_distribution")
            for name in (
                "zero",
                "positive_le_half",
                "gt_half",
                "negative",
                "le_half",
                "ge_half",
            ):
                row["pct_" + name] = (
                    100 * counts[name] / counts["total"] if counts else None
                )
            times = (record.get("target_times") or {}).get("times", {})
            for name, target in zip(
                ("t_10pct", "t_5pct", "t_1pct", "t_001pct"), TARGETS
            ):
                row[name] = (times.get(str(target)) or {}).get("seconds")
            writer.writerow(row)
    print(
        json.dumps(
            {
                "return_file": str(output / "informe66.json"),
                "csv": str(output / "instancias66.csv"),
                "root_vectors_summarized": sum(
                    s["root_vectors_summarized"] for s in summary
                ),
                "instances": len(result),
                "native_calls": 0,
                "jobs_submitted": 0,
                "errors": errors,
            }
        )
    )


if __name__ == "__main__":
    main()
