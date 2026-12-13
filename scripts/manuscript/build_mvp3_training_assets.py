"""Reconcile the S3 returns and render the matched training displays."""

import csv
import hashlib
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import seaborn as sns


DATA = Path(__file__).resolve().parents[2] / "manuscript/mvp3"
EVIDENCE = DATA / "evidence/s3-training"
JOBS = {"serial": ("2331817", 1845, 1), "ddp": ("2331818", 837, 4)}
GIB = 1024**3


def load_return(arm):
    job, elapsed, ranks = JOBS[arm]
    receipt = EVIDENCE / arm / "result.json"
    history = EVIDENCE / arm / "epochs.jsonl"
    result = json.loads(receipt.read_bytes())
    epochs = [json.loads(line) for line in history.read_bytes().splitlines()]
    assert (result["arm"], result["job_id"], result["status"], result["world_size"]) == (arm, job, "complete", ranks)
    assert [row["epoch"] for row in epochs] == list(range(1, 101))
    assert all((row["optimizer_updates"], row["graph_presentations"]) == (42, 168) for row in epochs)
    assert all(math.isfinite(row[k]) and row[k] >= 0 for row in epochs for k in ("train_loss", "validation_loss", "training_seconds", "validation_and_checkpoint_seconds"))
    assert result["epochs"] == len(epochs) and result["updates"] == sum(e["optimizer_updates"] for e in epochs)
    assert result["presentations"] == sum(e["graph_presentations"] for e in epochs)
    best = min(epochs, key=lambda row: (row["validation_loss"], row["epoch"]))
    assert (best["epoch"], best["validation_loss"]) == (result["best_epoch"], result["best_validation_loss"])
    assert math.isclose(sum(row["training_seconds"] for row in epochs), result["training_seconds"], abs_tol=1e-8)
    assert 0 < result["training_seconds"] <= result["training_validation_seconds"] <= result["worker_seconds"] <= elapsed
    assert len(result["step_gpu_ids"].split(",")) == len(result["gpu_peaks"]) == ranks
    assert [row["rank"] for row in result["gpu_peaks"]] == list(range(ranks))
    assert all("V100-SXM2-16GB" in row["gpu"] for row in result["gpu_peaks"])
    assert all(0 < row["allocator_peak_bytes"] <= row["allocator_peak_reserved_bytes"] for row in result["gpu_peaks"])
    result["slurm_elapsed_seconds"] = elapsed
    result["step_gpu_count_times_job_elapsed_hours"] = ranks * elapsed / 3600
    result["allocated_device_slots_times_job_elapsed_hours"] = len(result["allocated_gpu_ids"].split(",")) * elapsed / 3600
    result["epoch_100_train_loss"] = epochs[-1]["train_loss"]
    result["epoch_100_validation_loss"] = epochs[-1]["validation_loss"]
    result["maximum_allocated_gib"] = max(row["allocator_peak_bytes"] for row in result["gpu_peaks"]) / GIB
    result["maximum_reserved_gib"] = max(row["allocator_peak_reserved_bytes"] for row in result["gpu_peaks"]) / GIB
    result["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (receipt, history)}
    return result, epochs


def draw_curves(rows, summary):
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.15), layout="constrained", sharey=True)
    palette = sns.color_palette("colorblind", 2)
    styles = ("-", "--")
    for ax, (metric, title) in zip(axs, (("train_loss", "(a) Training"), ("validation_loss", "(b) Validation"))):
        for color, style, (arm, epochs) in zip(palette, styles, rows.items()):
            ax.plot([r["epoch"] for r in epochs], [r[metric] for r in epochs], linestyle=style, color=color, linewidth=1.1)
            if metric == "validation_loss":
                selected = summary[arm]
                ax.scatter(selected["best_epoch"], selected["best_validation_loss"], color=color, s=30,
                           marker="o" if arm == "serial" else "s", edgecolor="white", linewidth=0.5, zorder=4)
        ax.set(yscale="log", xlabel="Epoch", title=title, xlim=(1, 100))
        ax.set_xticks([1, 25, 50, 75, 100])
    axs[0].set_ylabel("Weighted binary cross-entropy")
    handles = [Line2D([], [], color=c, linestyle=s, label=label)
               for c, s, label in zip(palette, styles, ("Serial · 1 V100", "DDP · 4 V100s"))]
    axs[0].legend(handles=handles, frameon=False)
    fig.savefig(DATA / "figures/s3_training_curves.pdf", bbox_inches="tight")
    fig.savefig(DATA / "figures/s3_training_curves.png", dpi=250, bbox_inches="tight")
    plt.close(fig)


def draw_resources(summary):
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.65), layout="constrained")
    palette = sns.color_palette("colorblind", 2)
    clocks = ("preparation_seconds", "training_seconds", "training_validation_seconds", "slurm_elapsed_seconds")
    for i, (arm, row) in enumerate(summary.items()):
        offset = (i - 0.5) * 0.30
        label = "Serial" if i == 0 else "DDP"
        axs[0].barh([j + offset for j in range(4)], [row[k] for k in clocks], height=0.27, color=palette[i], label=label)
        axs[1].barh([offset, 1 + offset], [row["maximum_allocated_gib"], row["maximum_reserved_gib"]],
                    height=0.27, color=palette[i])
    axs[0].set(xlabel="Seconds", yticks=list(range(4)),
               yticklabels=["Preparation", "Training loop", "Training + validation", "Whole Slurm job"])
    axs[1].set(xlabel="GiB per GPU", yticks=[0, 1], yticklabels=["Allocated peak", "Reserved peak"])
    axs[0].legend(frameon=False, loc="upper right")
    for ax in axs:
        ax.invert_yaxis()
    fig.savefig(DATA / "figures/s3_training_resources.pdf", bbox_inches="tight")
    plt.close(fig)


def main():
    returns = {arm: load_return(arm) for arm in JOBS}
    results = {arm: pair[0] for arm, pair in returns.items()}
    histories = {arm: pair[1] for arm, pair in returns.items()}
    for field in ("initial_state_sha256", "pos_weight", "manifest_sha256", "schedule_sha256", "model_source_commit", "runtime_torch"):
        assert results["serial"][field] == results["ddp"][field]
    assert results["serial"]["manifest_sha256"] == "308140a9c16195a6262485731fb54bea7c0e8e9fc92a7c4e6e6f62b8d33355d5"
    selected = min(results, key=lambda arm: results[arm]["best_validation_loss"])
    report = {"arms": results, "selected_by_validation": selected,
              "speedup_serial_over_ddp": {key: results["serial"][key] / results["ddp"][key] for key in
                  ("training_seconds", "training_validation_seconds", "slurm_elapsed_seconds")}}
    (DATA / "s3-training-summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (DATA / "s3-training-epochs.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["arm", *histories["serial"][0]])
        writer.writeheader()
        writer.writerows({"arm": arm, **row} for arm, history in histories.items() for row in history)
    sns.set_theme(style="whitegrid", context="paper", font="DejaVu Sans", font_scale=1.1)
    plt.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42})
    draw_curves(histories, results)
    draw_resources(results)
    print(json.dumps({"validated_epochs": {arm: len(rows) for arm, rows in histories.items()},
                      "selected_by_validation": selected, **report["speedup_serial_over_ddp"]}))


if __name__ == "__main__":
    main()
