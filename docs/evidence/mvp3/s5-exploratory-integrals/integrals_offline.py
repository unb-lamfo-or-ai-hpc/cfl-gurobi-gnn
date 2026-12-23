"""Compute exploratory areas of retained S4 solver trajectories, without solving."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from zipfile import ZipFile

EVIDENCE_SHA256 = "295e915c8d2a2bbfadb78dd02da590c9a93ab71c3c9c9bf497925ff9fa67ce7a"


def gap(upper, lower):
    """Directional extension of Berthold's bounded distance for reference overshoots."""
    if upper is None or lower is None:
        return 1.0
    if upper <= lower:
        return 0.0
    if upper * lower < 0:
        return 1.0
    return (upper - lower) / max(abs(upper), abs(lower))


def trace(journal, native):
    records = {}
    for frame in journal["target_and_minute_frames"] + journal["candidate_frames"]:
        if frame["where"] in {"MIP", "MIPSOL", "MIPNODE"}:
            records[frame["callback_ordinal"]] = (
                frame["native_runtime"]["value"],
                frame["OBJBST"]["value"],
                frame["OBJBND"]["value"],
            )
    points = [records[i] for i in sorted(records) if records[i][0] is not None]
    runtime = native["native_runtime"]["value"]
    if not all(0 <= r[0] <= runtime for r in points):
        raise ValueError("Callback outside native runtime")
    points.sort(key=lambda row: row[0])
    points.append(
        (runtime, native["native_primal"]["value"], native["native_bound"]["value"])
    )
    return points


def integrate(points, horizon, primal_ref, dual_ref, tolerance):
    # A reported improvement is credited at its retained timestamp. Between
    # observations each previously available bound is carried forward.
    upper = lower = None
    prior = 0.0
    totals = defaultdict(float)
    max_interval = 0.0
    conflicting = 0
    for timestamp, p, d in [row for row in points if row[0] <= horizon] + [
        (horizon, None, None)
    ]:
        length = timestamp - prior
        max_interval = max(max_interval, length)
        totals["primal"] += length * gap(upper, primal_ref)
        totals["dual"] += length * gap(dual_ref, lower)
        totals["primal_dual"] += length * gap(upper, lower)
        totals["without_primal"] += length * (upper is None)
        totals["without_dual"] += length * (lower is None)
        totals["reported_below_reference"] += length * (
            primal_ref is not None
            and upper is not None
            and upper < primal_ref - tolerance
        )
        prior = timestamp
        new_upper = (
            min(x for x in (upper, p) if x is not None)
            if upper is not None or p is not None
            else None
        )
        new_lower = (
            max(x for x in (lower, d) if x is not None)
            if lower is not None or d is not None
            else None
        )
        if (
            new_upper is not None
            and new_lower is not None
            and new_lower > new_upper + tolerance
        ):
            # Keep prior compatible bounds for the joint estimate. Record the
            # incompatibility rather than converting it into zero gap.
            conflicting += 1
            continue
        upper, lower = new_upper, new_lower
    return {
        "primal_gap_seconds": totals["primal"] if primal_ref is not None else None,
        "dual_gap_seconds": totals["dual"] if dual_ref is not None else None,
        "primal_dual_gap_seconds": totals["primal_dual"],
        "max_unsampled_interval_s": max_interval,
        "until_first_reported_primal_s": totals["without_primal"],
        "until_first_reported_dual_s": totals["without_dual"],
        "reported_below_audited_reference_s": totals["reported_below_reference"]
        if primal_ref is not None
        else None,
        "conflicting_updates_skipped": conflicting,
    }


def calculate(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != EVIDENCE_SHA256:
        raise ValueError("S4 evidence SHA-256 differs")
    parents = defaultdict(dict)
    with ZipFile(archive) as z:
        plan = json.loads(z.read("plan.json"))
        if len(plan["cells"]) != 45 or z.testzip() is not None:
            raise ValueError("Invalid S4 archive")
        for cell in plan["cells"]:
            alias, method = cell["alias"], cell["method"]
            subdir = f"{alias}/{method}/"
            metrics = json.loads(z.read(subdir + "metrics.json"))
            if metrics["cell_id"] != cell["cell_id"] or method in parents[alias]:
                raise ValueError("Cell identity differs")
            journal = json.loads(z.read(subdir + "journal-summary.json"))
            native = metrics["native"]
            parents[alias][method] = {
                "family": cell["resource_profile"],
                "points": trace(journal, native),
                "final": metrics["final_audit"] or {},
                "runtime": native["native_runtime"]["value"],
                "status": native["native_status"],
            }
    rows = []
    for alias, methods in parents.items():
        if set(methods) != {"B", "R", "G"}:
            raise ValueError("Incomplete trio")
        horizon = min(28800.0, *(r["runtime"] for r in methods.values()))
        tol = 1e-6
        primal_ref = min(
            (
                r["final"]["recomputed_objective"]
                for r in methods.values()
                if r["final"].get("status") == "qualified"
            ),
            default=None,
        )
        dual_ref = max(
            (
                d
                for r in methods.values()
                for _, p, d in r["points"]
                if d is not None
                and (p is None or d <= p + tol)
                and (primal_ref is None or d <= primal_ref + tol)
            ),
            default=None,
        )
        for method, run in methods.items():
            values = integrate(run["points"], horizon, primal_ref, dual_ref, tol)
            rows.append(
                {
                    "alias": alias,
                    "family": run["family"],
                    "method": method,
                    "native_status": run["status"],
                    "final_audit_status": run["final"].get("status"),
                    "native_reconciled_runtime_s": run["runtime"],
                    "common_horizon_s": horizon,
                    "best_audited_final_primal": primal_ref,
                    "best_compatible_reported_dual": dual_ref,
                    **values,
                    **{
                        f"{metric}_integral_normalized": values[f"{metric}_gap_seconds"]
                        / horizon
                        if values[f"{metric}_gap_seconds"] is not None
                        else None
                        for metric in ("primal", "dual", "primal_dual")
                    },
                }
            )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    rows = calculate(args.archive)
    with args.csv.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for family in ("easy", "medium", "hard"):
        group = [r for r in rows if r["family"] == family]
        for metric in ("primal", "dual", "primal_dual"):
            columns = {}
            for method in ("B", "R", "G"):
                values = [
                    r[f"{metric}_integral_normalized"]
                    for r in group
                    if r["method"] == method
                    and r[f"{metric}_integral_normalized"] is not None
                ]
                columns[method] = {
                    "n": len(values),
                    "median": median(values) if values else None,
                }
            print(
                json.dumps({"family": family, "metric": metric, "by_method": columns})
            )


if __name__ == "__main__":
    main()
