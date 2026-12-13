"""Offline planning and Start admission for the paired MVP3 CPU evaluation."""

from collections import Counter

from .contract import digest, load_bundle, require
from .journal import AttemptStore

CHECKPOINT_SHA256 = "859ec196b0a4af8888918613bdf5a23205bc42e9c7666a5720e8288029ce9a85"
GUIDANCE_SHA256 = "fc2d11d6b69b798961f83279e7fb509652818222ab3b85b004b0db2d09e0ed77"
EVIDENCE = {"easy": 4, "medium": 5, "hard": 6}


def cpu_plan(bundle_path):
    bundle = load_bundle(bundle_path)
    contract = bundle["contract"]
    resources = contract["resources"]
    profiles = resources["solver_profiles"]
    ledger = [row for row in bundle["plan"]["cells"] if row["stage"] == "evaluation"]
    require(
        len(ledger) == 45
        and Counter(row["resource_profile"] for row in ledger)
        == {family: 3 * count for family, count in EVIDENCE.items()},
        "Evaluation ledger differs",
    )
    require(
        all(profile["requested_GPUs"] == 0 for profile in profiles.values()),
        "CPU profiles required",
    )
    return {
        "schema_version": "mvp3-s4-cpu-plan-v1",
        "scientific_execution_authorized": False,
        "checkpoint_sha256": CHECKPOINT_SHA256,
        "guidance_sha256": GUIDANCE_SHA256,
        "devices": {
            "graph": "cpu",
            "inference": "cpu",
            "start": "cpu",
            "gurobi": "cpu",
        },
        "maximum_active_cells": min(
            resources["maximum_jobs"], resources["maximum_Gurobi_sessions"]
        ),
        "maximum_active_cells_per_parent": resources["maximum_active_calls_per_parent"],
        "profiles": profiles,
        "parameters": contract["solver"]["profiles"]["evaluation"],
        "gap_targets": contract["solver"]["target_gaps"],
        "cells": ledger,
    }


def cpu_only(environment):
    require(
        environment.get("CUDA_VISIBLE_DEVICES", "") in {"", "-1", "NoDevFiles"}
        and not any(
            environment.get(name) for name in ("SLURM_JOB_GPUS", "SLURM_STEP_GPUS")
        ),
        "A CPU-only allocation is required",
    )


def native_gap_snapshot(frame):
    if frame.get("where") not in {"MIP", "MIPSOL", "MIPNODE"}:
        return None
    primal = frame["OBJBST"]["value"]
    bound = frame["OBJBND"]["value"]
    stamp = frame["native_runtime"]["value"]
    if primal is None or bound is None or stamp is None or bound > primal:
        return None
    gap = (
        (primal - bound) / abs(primal)
        if primal
        else (0.0 if bound == 0 else float("inf"))
    )
    return {"seconds": stamp, "gap": gap, "callback_ordinal": frame["callback_ordinal"]}


class EvaluationStore(AttemptStore):
    """Retain one progress sample per native second plus each first gap crossing."""

    def __init__(self, folder, binding, targets, **limits):
        super().__init__(folder, binding, **limits)
        self.unreached = set(targets)
        self.last_second = {}

    def append(self, payload, *, critical=False):
        if payload.get("kind") != "native_callback":
            return super().append(payload, critical=critical)
        snapshot = native_gap_snapshot(payload)
        crossing = {
            target
            for target in self.unreached
            if snapshot is not None and snapshot["gap"] <= target
        }
        scope = payload["where"]
        runtime = payload["native_runtime"]["value"]
        second = None if runtime is None else int(runtime)
        if not (
            critical
            or crossing
            or scope not in self.last_second
            or second != self.last_second[scope]
        ):
            return None
        result = super().append(payload, critical=critical or bool(crossing))
        if result is not None:
            self.last_second[scope] = second
            self.unreached.difference_update(crossing)
        return result


def native_start(binding, identity, matrix, artifact):
    """Translate original-column CPU support into a NativeSession Start record."""
    method = binding["key"]["method"]
    assignments = [] if artifact is None else artifact["assignments"]
    require((artifact is None) == (method == "B"), "Start does not belong to this arm")
    require(
        artifact is None or artifact["device"] == "cpu", "CPU-generated Start required"
    )
    binary_count = sum(row["domain"] == "B" for row in matrix.variables)
    require(len(assignments) <= binary_count // 10, "CPU support cap exceeded")
    support = []
    for position, value in assignments:
        require(
            type(position) is int
            and 0 <= position < identity["variables"]
            and type(value) is int
            and value in (0, 1),
            "Invalid Start assignment",
        )
        original = matrix.variables[position]
        require(
            original["domain"] == "B"
            and original["lower"] <= value <= original["upper"],
            "Start assignment violates the original domain",
        )
        support.append(
            {
                "position": position,
                "value": value,
                "variable_name": original["name"],
                "lower_bound": original["lower"],
                "upper_bound": original["upper"],
            }
        )
    return {
        "key": binding["key"],
        "model_sha256": identity["model_sha256"],
        "variable_order_sha256": identity["variable_order_sha256"],
        "original_variable_count": identity["variables"],
        "binary_count": binary_count,
        "frozen_policy_sha256": None if artifact is None else GUIDANCE_SHA256,
        "root_artifact_sha256": None if artifact is None else artifact["root_sha256"],
        "predictor_sha256": CHECKPOINT_SHA256 if method == "G" else None,
        "support": support,
        "support_sha256": digest(
            [
                {k: row[k] for k in ("position", "variable_name", "value")}
                for row in support
            ]
        ),
        "ones_count": sum(row["value"] for row in support),
    }
