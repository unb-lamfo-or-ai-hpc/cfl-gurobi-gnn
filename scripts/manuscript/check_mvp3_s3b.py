"""Reconcile the S3-B receipt summaries without opening weights, graphs or a solver."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean


TEST = ("E14", "E17", "E27", "E29", "M10", "M18", "M21", "M22", "M26")
HARD = ("H0", "H5", "H10", "H15", "H20", "H25")
VALIDATION = {"E1", "E2", "E6", "E10", "E18", "M0", "M1", "M4", "M29"}
HASH = re.compile(r"[a-f0-9]{64}")
METRICS = ("precision", "recall", "f1", "average_precision", "trapezoidal_pr_auc")
COUNTS = ("n_binary", "positives", "tp", "fp", "fn", "tn")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_scores(row):
    n, positive, tp, fp, fn, tn = (row[key] for key in COUNTS)
    require(all(type(row[key]) is int and row[key] >= 0 for key in COUNTS)
            and n == tp + fp + fn + tn and positive == tp + fn, "Confusion counts differ")
    for key, value in zip(METRICS, (tp / (tp + fp), tp / positive, 2 * tp / (2 * tp + fp + fn))):
        require(math.isclose(row[key], value, abs_tol=1e-12), f"{key} differs")
    require(all(0 <= row[k] <= 1 for k in METRICS), "Invalid metric")


def reconcile(directory):
    data, hashes = {}, {}
    for filename in ("guidance-freeze", "heldout-metrics", "s3b-collection"):
        raw = (directory / f"{filename}.json").read_bytes()
        data[filename] = json.loads(raw)
        hashes[filename] = hashlib.sha256(raw).hexdigest()
    freeze, heldout, collection = data.values()
    require(collection["guidance_sha256"] == heldout["policy_sha256"] == hashes["guidance-freeze"],
            "Receipts do not bind to the same policy")
    require(freeze["selected_arm"] == "ddp" and freeze["selected_epoch"] == 74
            and freeze["checkpoint_sha256"] == "859ec196b0a4af8888918613bdf5a23205bc42e9c7666a5720e8288029ce9a85"
            and len(freeze["validation_parents"]) == 9 and set(freeze["validation_parents"]) == VALIDATION,
            "Checkpoint or validation split differs")
    require(freeze["R"] == "canonical_binary_root_scores"
            and freeze["G"] == "sigmoid_of_FP32_logits_with_frozen_prenorm"
            and freeze["tails_inclusive"] == [0.1, 0.9]
            and (freeze["low_tail_assignment"], freeze["high_tail_assignment"]) == (0, 1)
            and freeze["support_cap"] == "floor(binary_variables/10)"
            and freeze["ranking"] == "descending_abs_2score_minus_1"
            and freeze["tie_break"] == "original_variable_order"
            and freeze["support_matching"] is False, "Start policy differs")
    require(0 <= freeze["prediction_threshold"] <= 1 and 0 <= freeze["validation_pooled_f1"] <= 1,
            "Invalid validation metrics")
    require(collection["status"] == "complete" and collection["optimizer_calls"] == collection["training_steps"] == 0,
            "Unexpected S3-B operation")
    require(tuple(row["alias"] for row in collection["parents"]) == TEST + HARD
            and tuple(row["alias"] for row in heldout["by_parent"]) == TEST, "Unexpected evaluation roster")
    pooled = heldout["pooled"]
    by_parent = {row["alias"]: row for row in heldout["by_parent"]}
    reports = []
    for parent in collection["parents"]:
        starts = parent["starts"]
        require(tuple(row["method"] for row in starts) == ("R", "G"), "Incomplete pair")
        require(HASH.fullmatch(parent["scores_sha256"]) and all(math.isfinite(parent[k]) and parent[k] >= 0
                for k in ("model_graph_seconds", "inference_seconds")), "Invalid scoring receipt")
        for row in starts:
            require(row["binary_variables"] == starts[0]["binary_variables"] > 0
                    and 0 <= row["ones"] <= row["count"] <= row["binary_variables"] // 10
                    and HASH.fullmatch(row["sha256"]) and math.isfinite(row["start_seconds"])
                    and row["start_seconds"] >= 0, "Invalid Start receipt")
        alias = parent["alias"]
        if alias in by_parent:
            require(starts[0]["binary_variables"] == by_parent[alias]["n_binary"], "Binary supports differ")
            check_scores(by_parent[alias])
        reports.append({**{k: parent[k] for k in ("alias", "model_graph_seconds", "inference_seconds", "scores_sha256")},
                        "starts": [{k: v for k, v in row.items() if k != "file"} for row in starts]})
    check_scores(pooled)
    require(all(pooled[k] == sum(row[k] for row in by_parent.values()) for k in COUNTS), "Pooled counts differ")
    require(all(math.isclose(heldout["macro"][k], mean(row[k] for row in by_parent.values()), abs_tol=1e-12)
                for k in METRICS), "Macro scores differ")
    require(math.isfinite(collection["seconds"]) and collection["seconds"] > 0
            and 0 < collection["peak_cuda_allocated_bytes"] <= collection["peak_cuda_reserved_bytes"],
            "Invalid S3-B resource measurements")
    return {
        "receipt_sha256": hashes,
        "slurm": {"job_id": "2332388", "state": "COMPLETED", "elapsed_seconds": 1140, "cpus": 8, "requested_memory_gib": 64},
        "policy": freeze,
        "heldout": heldout,
        "pilot": {**{k: v for k, v in collection.items() if k != "parents"}, "parents": reports},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(reconcile(args.receipts), indent=2, allow_nan=False) + "\n", encoding="utf-8")
